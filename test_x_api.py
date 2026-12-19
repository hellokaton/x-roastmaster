import os
import unittest
from unittest.mock import patch

import requests

with patch.dict(os.environ, {"OPENAI_KEY": "test", "BLIPBIRD_API_KEY": "test"}, clear=True):
    from x_api import TwitterAPI


class TwitterReadTests(unittest.TestCase):
    @patch("x_api.requests.get")
    def test_profile_and_timeline(self, get):
        get.return_value.status_code = 200
        get.return_value.json.side_effect = [
            {"status": "success", "data": {"id": "42"}},
            {"tweets": [{"text": "demo"}]},
        ]
        api = TwitterAPI("old", use_cache=False, blipbird_key="new")
        user = api.user_info("demo")
        self.assertEqual(api.user_tweets(user["id"], "a+b=")["tweets"][0]["text"], "demo")
        for call in get.call_args_list:
            self.assertTrue(call.args[0].startswith("https://api.blipbird.com/twitter/"))
            self.assertEqual(call.kwargs["headers"]["X-API-Key"], "new")
            self.assertFalse(call.kwargs["allow_redirects"])
        self.assertEqual(get.call_args.kwargs["params"], {"userId": "42", "cursor": "a+b="})

    @patch("x_api.requests.get")
    def test_no_cross_provider_retry(self, get):
        get.return_value.status_code = 410
        get.return_value.raise_for_status.side_effect = requests.HTTPError("410 Gone")
        with self.assertRaisesRegex(Exception, "410"):
            TwitterAPI("old", use_cache=False).user_info("demo")
        get.assert_called_once()
        self.assertEqual(get.call_args.args[0], "https://api.twitterapi.io/twitter/user/info")

    @patch("x_api.requests.get")
    def test_error_does_not_enter_cache(self, get):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"status": "error", "msg": "missing"}
        api = TwitterAPI("", use_cache=False, blipbird_key="new")
        with patch.object(api.cache, "set") as save:
            with self.assertRaisesRegex(Exception, "missing"):
                api.user_info("demo")
            save.assert_not_called()

    @patch("x_api.requests.get")
    def test_cache_keys_are_separate(self, get):
        for key, expected in [("", "user_info:demo"), ("new", "blipbird:user_info:demo")]:
            api = TwitterAPI("old", use_cache=False, blipbird_key=key)
            with patch.object(api.cache, "get", return_value={"id": "42"}) as read:
                self.assertEqual(api.user_info("demo")["id"], "42")
                read.assert_called_once_with(expected)
        get.assert_not_called()
