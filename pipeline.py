"""
Nova AI Video Agent - Pipeline (Step 1-4)
-----------------------------------------
1. Fetches most-viewed YouTube Shorts from recent days via YouTube Data API v3
2. Analyzes each video with Google Gemini to extract scene descriptions + image/video prompts
3. Generates an original cartoon-style image via Pollinations AI (Flux)
4. Animates the image into a 5-second Ken Burns zoom video via MoviePy + PIL
"""

import io
import json
import os
import re
import sys
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image

try:
    from moviepy import VideoClip  # moviepy 2.x
except ImportError:
    from moviepy.editor import VideoClip  # moviepy 1.x fallback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
FALLBACK_GEMINI_MODELS = ["gemini-2.5-flash", "gemini-2.5-pro"]
_client = None


def get_api_status():
    """Returns non-sensitive readiness flags for required API keys."""
    load_dotenv(BASE_DIR / ".env", override=False)
    yt_key = (os.getenv("YOUTUBE_API_KEY") or "").strip()
    gem_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    return {
        "youtube_ready": bool(yt_key) and "your_" not in yt_key.lower(),
        "gemini_ready": bool(gem_key) and "your_" not in gem_key.lower(),
    }


def _get_youtube_api_key():
    load_dotenv(BASE_DIR / ".env", override=False)
    key = (os.getenv("YOUTUBE_API_KEY") or "").strip()
    if not key:
        raise ValueError(
            "YOUTUBE_API_KEY is missing. Add it to your '.env' file in the project root."
        )
    return key


def _get_gemini_client():
    global _client
    load_dotenv(BASE_DIR / ".env", override=False)
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        raise ValueError(
            "GEMINI_API_KEY is missing. Add it to your '.env' file in the project root."
        )
    if _client is None:
        _client = genai.Client(api_key=key)
    return _client


def _extract_json_object(raw_text):
    """Safely extracts and parses the JSON object from an LLM response."""
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{[\s\S]*\}", cleaned)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def get_trending_shorts(max_results=5, days=30):
    """
    Fetches most-viewed YouTube Shorts from the past `days` days.
    Returns a list of dicts containing `title`, `url`, and optional metadata.
    """
    try:
        api_key = _get_youtube_api_key()
    except ValueError as e:
        print(e)
        return []

    max_results = max(1, int(max_results))
    published_after = (
        (datetime.now(timezone.utc) - timedelta(days=days))
        .isoformat()
        .replace("+00:00", "Z")
    )

    url = "https://www.googleapis.com/youtube/v3/search"
    params = {
        "part": "snippet",
        "q": "shorts",
        "type": "video",
        "order": "viewCount",
        "publishedAfter": published_after,
        "maxResults": min(50, max(10, max_results * 3)),
        "key": api_key,
    }

    for attempt in range(3):
        try:
            response = requests.get(url, params=params, timeout=15)
            if response.status_code != 200:
                try:
                    err_data = response.json()
                    err_msg = err_data.get("error", {}).get("message", response.text[:200])
                except ValueError:
                    err_msg = response.text[:200]
                print(f"YouTube API Error ({response.status_code}): {err_msg}")
                return []

            data = response.json()
            videos = []
            seen_ids = set()
            for item in data.get("items", []):
                video_id = item.get("id", {}).get("videoId")
                if not video_id or video_id in seen_ids:
                    continue
                seen_ids.add(video_id)
                snippet = item.get("snippet", {})
                title = snippet.get("title", "Untitled Short")
                channel = snippet.get("channelTitle", "")
                yt_url = f"https://youtube.com/watch?v={video_id}"
                videos.append({"title": title, "url": yt_url, "channel": channel})
                if len(videos) >= max_results:
                    break

            return videos

        except requests.exceptions.ConnectionError:
            print(f"Attempt {attempt + 1}: YouTube connection error.")
            time.sleep(2)
        except requests.exceptions.Timeout:
            print(f"Attempt {attempt + 1}: YouTube API timeout.")
            time.sleep(2)
        except Exception as e:
            print(f"Attempt {attempt + 1}: YouTube fetch error - {e}")
            time.sleep(2)

    print("Error: Could not reach YouTube Data API.")
    return []


def analyze_video(youtube_url):
    """
    Sends a YouTube URL to Gemini and returns structured scene descriptions
    and original image/video generation prompts.
    """
    try:
        client = _get_gemini_client()
    except ValueError as e:
        print(e)
        return None

    prompt = """
    Watch this video and reply ONLY in valid JSON (no markdown fences, no extra prose):
    {
      "scenes": [
        {"description": "what happens in this scene", "mood": "mood/tone"}
      ],
      "image_prompt": "a fresh, original image-generation prompt inspired by the theme/style of this video (never copy directly). Always include 'flat cartoon illustration style' explicitly, and never request photorealistic real people.",
      "video_prompt": "a concise 5-second animation motion prompt describing how the scene moves"
    }
    """

    models_to_try = [DEFAULT_GEMINI_MODEL] + [
        m for m in FALLBACK_GEMINI_MODELS if m != DEFAULT_GEMINI_MODEL
    ]

    response_text = None
    for model_name in models_to_try:
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=types.Content(
                        parts=[
                            types.Part(file_data=types.FileData(file_uri=youtube_url)),
                            types.Part(text=prompt),
                        ]
                    ),
                )
                response_text = getattr(response, "text", None)
                if response_text:
                    break
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                    print(f"Gemini rate limit ({model_name}). Waiting 35s before retry {attempt + 1}/3...")
                    time.sleep(35)
                elif "404" in error_str or "NOT_FOUND" in error_str:
                    print(f"Model {model_name} unavailable, trying fallback model...")
                    break
                else:
                    print(f"Gemini API Exception ({model_name}): {e}")
                    break
        if response_text:
            break

    if not response_text:
        print("Gemini returned no usable response.")
        return None

    parsed = _extract_json_object(response_text)
    if not isinstance(parsed, dict):
        print("Could not parse JSON from Gemini response:")
        print(response_text[:400])
        return None

    # Normalize required fields so downstream steps never hit KeyError
    scenes = parsed.get("scenes")
    if not isinstance(scenes, list):
        scenes = []

    image_prompt = parsed.get("image_prompt")
    if not isinstance(image_prompt, str) or not image_prompt.strip():
        first_desc = scenes[0].get("description", "") if scenes and isinstance(scenes[0], dict) else ""
        image_prompt = f"flat cartoon illustration style scene: {first_desc}".strip()

    video_prompt = parsed.get("video_prompt")
    if not isinstance(video_prompt, str) or not video_prompt.strip():
        video_prompt = "Gentle camera zoom and subtle animated motion over 5 seconds."

    return {
        "scenes": scenes,
        "image_prompt": image_prompt.strip(),
        "video_prompt": video_prompt.strip(),
    }


def generate_image(prompt, filename="generated_image.png"):
    """
    Generates an original cartoon illustration via Pollinations AI (Flux)
    and verifies the returned bytes decode as a valid image.
    """
    styled_prompt = (
        f"{prompt}, in the style of a flat vector cartoon illustration, "
        f"bold outlines, bright flat colors, Pixar-style character design, "
        f"digital illustration, not photorealistic, family-friendly animation art"
    )

    encoded_prompt = urllib.parse.quote(styled_prompt)
    url = (
        f"https://image.pollinations.ai/prompt/{encoded_prompt}"
        f"?width=1024&height=1024&nologo=true&enhance=true&model=flux"
    )

    for attempt in range(3):
        try:
            response = requests.get(url, timeout=60)
            if response.status_code != 200:
                print(f"Attempt {attempt + 1}: Image generation returned HTTP {response.status_code}")
                time.sleep(3)
                continue

            content_type = (response.headers.get("content-type") or "").lower()
            if content_type and not content_type.startswith("image/"):
                print(f"Attempt {attempt + 1}: Unexpected content-type '{content_type}'")
                time.sleep(3)
                continue

            # Verify valid image bytes before writing to disk
            with Image.open(io.BytesIO(response.content)) as img:
                img.load()
                rgb_img = img.convert("RGB")
                rgb_img.save(filename, format="PNG")
            return filename
        except Exception as e:
            print(f"Attempt {attempt + 1}: Error generating image: {e}")
            time.sleep(3)

    return None


def generate_video(image_path, output_path="output_video.mp4", duration=5, fps=24, zoom_amount=0.15):
    """
    Ken Burns effect: converts a static image into a smooth zoom-in MP4 clip locally.
    """
    resample_filter = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)

    with Image.open(image_path) as src:
        img = src.convert("RGB")
        w, h = img.size

    def make_frame(t):
        progress = min(1.0, max(0.0, t / duration))
        scale = 1.0 + zoom_amount * progress
        new_w, new_h = max(w, int(w * scale)), max(h, int(h * scale))
        resized = img.resize((new_w, new_h), resample_filter)
        left = (new_w - w) // 2
        top = (new_h - h) // 2
        cropped = resized.crop((left, top, left + w, top + h))
        return np.array(cropped)

    clip = VideoClip(make_frame, duration=duration)
    try:
        clip.write_videofile(output_path, fps=fps, codec="libx264", audio=False, logger=None)
    finally:
        clip.close()
    return output_path


def process_video(video, index, progress_callback=None):
    """Runs one video through the full pipeline: analyze -> image -> video."""
    def report(msg):
        print(msg)
        if progress_callback:
            progress_callback(msg)

    report(f"Analyzing video {index}: {video['title']}")
    result = analyze_video(video["url"])
    if not result:
        report(f"Video {index} skipped — Gemini returned no valid analysis.")
        return None

    result["source_title"] = video.get("title", "")
    result["source_url"] = video.get("url", "")

    json_filename = f"output_{index}.json"
    with open(json_filename, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    report(f"Saved metadata: {json_filename}")

    image_filename = f"generated_image_{index}.png"
    image_path = generate_image(result["image_prompt"], filename=image_filename)
    if not image_path:
        report(f"Video {index} — image generation failed, skipping video render.")
        return None
    report(f"Saved frame: {image_path}")

    video_filename = f"output_video_{index}.mp4"
    video_path = generate_video(image_path, output_path=video_filename)
    report(f"Rendered clip: {video_path}")

    return {"json": json_filename, "image": image_path, "video": video_path}


def main():
    print("STEP 1: Searching trending Shorts (last 30 days)...")
    shorts = get_trending_shorts()

    if not shorts:
        print("No videos found. Check YOUTUBE_API_KEY or quota.")
        return

    for i, v in enumerate(shorts, start=1):
        print(f"{i}. {v['title']} -> {v['url']}")

    results = []
    for i, video in enumerate(shorts, start=1):
        outcome = process_video(video, i)
        if outcome:
            results.append(outcome)

    print(f"DONE: {len(results)} / {len(shorts)} videos processed.")
    for r in results:
        print(f"  - {r['video']}")


if __name__ == "__main__":
    main()
