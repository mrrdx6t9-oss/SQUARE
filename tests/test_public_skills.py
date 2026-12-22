"""Offline tests for 4.2 — never contact live APIs or require real keys."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from skills import build_registry, handle_skill_command
from skills import http, news, weather
from skills.__main__ import main as standalone_main
from skills.core import SkillUnavailableError

PLACE = [{"name": "Kolkata", "state": "West Bengal", "country": "IN", "lat": 22.57, "lon": 88.36}]
WEATHER = {"main": {"temp": 24.5, "feels_like": 25, "humidity": 62},
           "weather": [{"description": "clear sky"}], "wind": {"speed": 2},
           "dt": 1700000000}
ARTICLE = {"title": "Example headline", "url": "https://example.org/article",
           "source": {"name": "Example Publisher"}, "publishedAt": "2025-01-02T12:00:00Z"}


class PublicSkillTests(unittest.TestCase):
    def setUp(self):
        self.registry = build_registry()
        self.keys = patch.dict(os.environ, {
            "OPENWEATHER_API_KEY": "fake-weather-key", "GNEWS_API_KEY": "fake-news-key",
        })
        self.keys.start()
        self.addCleanup(self.keys.stop)

    def test_registry_lists_both_public_skills(self):
        listing = handle_skill_command(self.registry, "skills")
        self.assertIn("/skill weather", listing)
        self.assertIn("/skill news", listing)
        self.assertIn("/skill time", listing)

    def test_weather_location_then_metric_data(self):
        with patch("skills.weather.get_json", side_effect=[PLACE, WEATHER]) as request:
            result = self.registry.execute("weather", "Kolkata,IN")
        self.assertTrue(result.ok)
        self.assertIn("Kolkata, West Bengal, IN", result.message)
        self.assertIn("24.5 °C", result.message)
        self.assertIn("62%", result.message)
        self.assertIn("7.2 km/h", result.message)
        self.assertIn("UTC", result.message)
        self.assertIn("OpenWeather", result.message)
        self.assertNotIn("fake-weather-key", result.message)
        first, second = request.call_args_list
        self.assertEqual(first.args[0], weather.GEOCODE_URL)
        self.assertEqual(first.args[1]["q"], "Kolkata,IN")
        self.assertEqual(second.args[0], weather.WEATHER_URL)
        self.assertEqual(second.args[1]["units"], "metric")
        self.assertEqual(second.args[1]["lat"], PLACE[0]["lat"])

    def test_weather_missing_city_or_bad_coordinates(self):
        with patch("skills.weather.get_json", return_value=[]) as request:
            result = self.registry.execute("weather", "Unknown City")
        self.assertEqual(result.status, "failed")
        self.assertIn("City not found", result.message)
        request.assert_called_once()
        with patch("skills.weather.get_json", return_value=[{"name": "X", "lat": 9000, "lon": 0}]) as request:
            self.assertEqual(self.registry.execute("weather", "X").status, "failed")
            request.assert_called_once()

    def test_weather_bad_data_is_isolated_and_missing_optional_data_is_not_invented(self):
        with patch("skills.weather.get_json", side_effect=[PLACE, {}]):
            self.assertEqual(self.registry.execute("weather", "Kolkata").status, "failed")
        with patch("skills.weather.get_json", side_effect=[PLACE, {
            "main": {"temp": 15}, "weather": [{"description": "rain"}],
        }]):
            result = self.registry.execute("weather", "Kolkata")
        self.assertTrue(result.ok)
        self.assertNotIn("Humidity", result.message)
        self.assertTrue(self.registry.execute("time").ok)

    def test_news_default_and_category(self):
        for command, category in [("", "general"), ("TECHNOLOGY", "technology")]:
            with self.subTest(category=category), patch("skills.news.get_json", return_value={"articles": [ARTICLE]}) as request:
                result = self.registry.execute("news", command)
            self.assertTrue(result.ok)
            self.assertIn(ARTICLE["title"], result.message)
            self.assertIn(ARTICLE["source"]["name"], result.message)
            self.assertIn(ARTICLE["publishedAt"], result.message)
            self.assertIn(ARTICLE["url"], result.message)
            self.assertIn("may be delayed", result.message)
            self.assertEqual(request.call_args.args[0], news.BASE_URL + "top-headlines")
            self.assertEqual(request.call_args.args[1], {"lang": "en", "max": 5, "category": category, "country": "in"})
            self.assertEqual(request.call_args.kwargs["headers"], {"X-Api-Key": "fake-news-key"})
            self.assertNotIn("fake-news-key", result.message)

    def test_news_search_topic_and_five_result_limit(self):
        entries = [dict(ARTICLE, title=f"Headline {n}", url=f"https://example.org/{n}") for n in range(10)]
        entries = [{"title": "Unsafe", "url": "javascript:alert(1)"}, entries[0], entries[0], *entries[1:]]
        with patch("skills.news.get_json", return_value={"articles": entries}) as request:
            result = self.registry.execute("news", "Artificial Intelligence")
        self.assertEqual(request.call_args.args[0], news.BASE_URL + "search")
        self.assertEqual(request.call_args.args[1]["q"], "Artificial Intelligence")
        self.assertNotIn("country", request.call_args.args[1])
        self.assertTrue(result.ok)
        self.assertIn("Headline 4", result.message)
        self.assertNotIn("Headline 5", result.message)
        self.assertEqual(result.message.count("Headline 0"), 1)
        self.assertNotIn("javascript:", result.message)

    def test_news_empty_or_malformed_result(self):
        with patch("skills.news.get_json", return_value={"articles": []}):
            result = self.registry.execute("news", "science")
        self.assertTrue(result.ok)
        self.assertIn("No matching headlines", result.message)
        with patch("skills.news.get_json", return_value={"errors": ["private provider body"]}):
            result = self.registry.execute("news")
        self.assertEqual(result.status, "failed")
        self.assertNotIn("private provider body", result.message)

    def test_news_sanitizes_terminal_control_sequences(self):
        article = dict(ARTICLE, title="Headline\x1b[2J\nSecond line")
        with patch("skills.news.get_json", return_value={"articles": [article]}):
            result = self.registry.execute("news")
        self.assertTrue(result.ok)
        self.assertNotIn("\x1b", result.message)
        self.assertIn("Second line", result.message)

    def test_missing_keys_and_invalid_inputs_make_no_requests(self):
        with patch.dict(os.environ, {"OPENWEATHER_API_KEY": "", "GNEWS_API_KEY": ""}), \
             patch("skills.weather.get_json") as weather_request, patch("skills.news.get_json") as news_request:
            self.assertIn("OPENWEATHER_API_KEY", self.registry.execute("weather", "Kolkata").message)
            self.assertIn("GNEWS_API_KEY", self.registry.execute("news").message)
            self.assertEqual(self.registry.execute("weather").status, "invalid_input")
            self.assertEqual(self.registry.execute("news", "x" * 201).status, "invalid_input")
            weather_request.assert_not_called()
            news_request.assert_not_called()
        self.assertTrue(self.registry.execute("time").ok)

    def test_standalone_skills_do_not_require_gemini(self):
        with patch.object(sys, "argv", ["skills", "time", "utc"]), patch("builtins.print") as output:
            self.assertEqual(standalone_main(), 0)
        self.assertIn("(UTC)", output.call_args.args[0])
        with patch.object(sys, "argv", ["skills", "missing"]), patch("builtins.print"):
            self.assertEqual(standalone_main(), 1)


class HttpTests(unittest.TestCase):
    def test_parameters_are_encoded_and_key_header_stays_out_of_url(self):
        with patch("skills.http.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value.read.return_value = json.dumps({"articles": []}).encode()
            data = http.get_json(news.BASE_URL + "search", {"q": "India & AI"}, provider="GNews",
                                 headers={"X-Api-Key": "not-a-real-key"})
        self.assertEqual(data, {"articles": []})
        request = opener.open.call_args.args[0]
        self.assertEqual(parse_qs(urlsplit(request.full_url).query), {"q": ["India & AI"]})
        self.assertEqual(request.get_header("X-api-key"), "not-a-real-key")
        self.assertNotIn("not-a-real-key", request.full_url)
        self.assertEqual(opener.open.call_args.kwargs["timeout"], http.TIMEOUT_SECONDS)
        self.assertIsInstance(factory.call_args.args[0], http._NoRedirect)
        self.assertIsNone(factory.call_args.args[0].redirect_request(None, None, 302, "", {}, "https://other.example/"))

    def test_http_failures_hide_response_bodies_and_credentials(self):
        for code, snippet in [(400, "rejected the request"), (401, "API key"), (403, "denied access"),
                              (429, "rate limit"), (503, "unavailable"), (302, "redirect")]:
            with self.subTest(code=code), patch("skills.http.build_opener") as factory:
                factory.return_value.open.side_effect = HTTPError(
                    "https://example.org/?appid=raw-secret", code, "internal-secret", {}, io.BytesIO(b"private body"))
                with self.assertRaises(SkillUnavailableError) as caught:
                    http.get_json(weather.WEATHER_URL, {}, provider="OpenWeather")
                self.assertIn(snippet, str(caught.exception))
                self.assertNotIn("secret", str(caught.exception))
                self.assertNotIn("private body", str(caught.exception))

    def test_network_timeout_bad_json_and_large_response(self):
        for failure in [URLError("internal detail"), TimeoutError("internal detail")]:
            with self.subTest(failure=failure), patch("skills.http.build_opener") as factory:
                factory.return_value.open.side_effect = failure
                with self.assertRaisesRegex(SkillUnavailableError, "Could not reach"):
                    http.get_json(weather.WEATHER_URL, {}, provider="OpenWeather")
        for body, message in [(b"not JSON", "unreadable"), (b"x" * (http.MAX_BYTES + 1), "too much data")]:
            with self.subTest(message=message), patch("skills.http.build_opener") as factory:
                factory.return_value.open.return_value.__enter__.return_value.read.return_value = body
                with self.assertRaisesRegex(SkillUnavailableError, message):
                    http.get_json(weather.WEATHER_URL, {}, provider="OpenWeather")

    def test_private_root_dotenv_and_environment_precedence(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(http, "ROOT", Path(folder)), patch.dict(os.environ, {}, clear=True):
            (Path(folder) / ".env").write_text("GNEWS_API_KEY=local-file-key\n")
            self.assertEqual(http.get_api_key("GNEWS_API_KEY"), "local-file-key")
            with patch.dict(os.environ, {"GNEWS_API_KEY": "override-key"}):
                self.assertEqual(http.get_api_key("GNEWS_API_KEY"), "override-key")

    def test_env_config_is_lazy_and_missing_file_friendly(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(http, "ROOT", Path(folder)), patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(SkillUnavailableError, "GNEWS_API_KEY"):
                http.get_api_key("GNEWS_API_KEY")
            with patch.dict(os.environ, {"GNEWS_API_KEY": "local-fake-key"}):
                self.assertEqual(http.get_api_key("GNEWS_API_KEY"), "local-fake-key")


if __name__ == "__main__":
    unittest.main()
