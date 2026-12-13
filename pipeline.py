"""
Nova AI Video Agent - Pipeline (Step 1-4)
-----------------------------------------
1. Fetches most-viewed YouTube Shorts via YouTube Data API v3
2. Analyzes each video with Google Gemini (gemini-3.5-flash-lite) to produce
   a broadcast script, scene breakdown, and original image/video prompts
3. Generates an original flat-cartoon illustration (Pollinations AI + safe fallback)
4. Renders a 5-second Ken Burns zoom MP4 clip locally via MoviePy + PIL
"""

import io
import json
import os
import re
import sys
import textwrap
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont

try:
    from moviepy import VideoClip  # moviepy 2.x
except ImportError:
    from moviepy.editor import VideoClip  # moviepy 1.x fallback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FALLBACK_GEMINI_MODELS = ["gemini-3.5-flash", "gemini-2.5-pro"]
POLLINATIONS_COOLDOWN_SECONDS = 46
_client = None
_last_pollinations_ts = 0.0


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
    Returns a list of dicts containing `title`, `url`, `channel`, and `description`.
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
                description = snippet.get("description", "")
                yt_url = f"https://youtube.com/watch?v={video_id}"
                videos.append({
                    "title": title,
                    "url": yt_url,
                    "channel": channel,
                    "description": description,
                })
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


def analyze_video(youtube_url, fallback_title="", fallback_description=""):
    """
    Sends a YouTube URL to Gemini and returns structured broadcast script,
    scene descriptions, and original image/video generation prompts.
    Falls back to text-based inspiration from title/description if video URI fails.
    """
    try:
        client = _get_gemini_client()
    except ValueError as e:
        print(e)
        return None

    prompt = """
    Watch this video and reply ONLY in valid JSON (no markdown fences, no extra prose):
    {
      "script": "A punchy 2-3 sentence original voiceover script (15-25 words) for a 5-second animated short inspired by this video's hook.",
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
        for attempt in range(2):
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
                    print(f"Gemini rate limit ({model_name}). Waiting 15s before retry...")
                    time.sleep(15)
                elif "404" in error_str or "NOT_FOUND" in error_str:
                    print(f"Model {model_name} unavailable, trying next model...")
                    break
                else:
                    print(f"Gemini video call warning ({model_name}): {e}")
                    break
        if response_text:
            break

    # Fallback: generate script + prompts from video title/description if video URI failed
    if not response_text and fallback_title:
        text_prompt = (
            f"A trending YouTube Short is titled: '{fallback_title}'. "
            f"Description: '{fallback_description[:300]}'.\n"
            + prompt
        )
        for model_name in models_to_try:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=text_prompt,
                )
                response_text = getattr(response, "text", None)
                if response_text:
                    break
            except Exception as e:
                print(f"Gemini text fallback warning ({model_name}): {e}")

    if not response_text:
        print("Gemini returned no usable response.")
        return None

    parsed = _extract_json_object(response_text)
    if not isinstance(parsed, dict):
        print("Could not parse JSON from Gemini response:")
        print(response_text[:400])
        return None

    scenes = parsed.get("scenes")
    if not isinstance(scenes, list):
        scenes = []

    script = parsed.get("script")
    if not isinstance(script, str) or not script.strip():
        descs = [s.get("description", "") for s in scenes if isinstance(s, dict) and s.get("description")]
        script = " ".join(descs[:2]).strip() or f"Watch this quick animated take inspired by {fallback_title or 'trending Shorts'}!"

    image_prompt = parsed.get("image_prompt")
    if not isinstance(image_prompt, str) or not image_prompt.strip():
        first_desc = scenes[0].get("description", "") if scenes and isinstance(scenes[0], dict) else fallback_title
        image_prompt = f"flat cartoon illustration style scene: {first_desc}".strip()

    video_prompt = parsed.get("video_prompt")
    if not isinstance(video_prompt, str) or not video_prompt.strip():
        video_prompt = "Gentle camera zoom and subtle animated motion over 5 seconds."

    return {
        "script": script.strip(),
        "scenes": scenes,
        "image_prompt": image_prompt.strip(),
        "video_prompt": video_prompt.strip(),
    }


def _render_fallback_storyboard(prompt, filename):
    """
    Deterministic local cartoon storyboard card if external image APIs are unavailable.
    Ensures the pipeline always produces a valid PNG for video rendering.
    """
    width, height = 1024, 1024
    img = Image.new("RGB", (width, height), (234, 239, 246))
    draw = ImageDraw.Draw(img)

    # Soft studio card background with warm amber accent banner
    draw.rounded_rectangle([56, 56, width - 56, height - 56], radius=40, fill=(246, 249, 253), outline=(203, 213, 225), width=4)
    draw.rounded_rectangle([96, 96, width - 96, 220], radius=24, fill=(245, 158, 11))
    draw.ellipse([width - 260, height - 260, width - 96, height - 96], fill=(219, 234, 254))
    draw.ellipse([110, height - 300, 310, height - 100], fill=(254, 243, 199))

    font_title = ImageFont.load_default(size=42) if hasattr(ImageFont, "load_default") else ImageFont.load_default()
    font_body = ImageFont.load_default(size=30) if hasattr(ImageFont, "load_default") else ImageFont.load_default()

    draw.text((132, 134), "NOVA STORYBOARD FRAME", fill=(255, 255, 255), font=font_title)
    wrapped = textwrap.wrap(prompt[:240], width=36)
    y = 300
    for line in wrapped[:8]:
        draw.text((120, y), line, fill=(15, 23, 42), font=font_body)
        y += 52

    img.save(filename, format="PNG")
    return filename


def generate_image(prompt, filename="generated_image.png", status_callback=None):
    """
    Generates an original cartoon illustration via Pollinations AI (free tier: 1 image / 45s per IP)
    and verifies the returned bytes decode as a valid image.
    Falls back to a local storyboard frame only if all network attempts fail.
    """
    global _last_pollinations_ts

    def notify(msg):
        print(msg)
        if status_callback:
            status_callback(msg)

    short_prompt = prompt[:260].strip()
    styled_prompt = (
        f"{short_prompt}, flat vector cartoon illustration style, "
        f"bold outlines, vibrant colors, animation art, not photorealistic"
    )
    encoded_prompt = urllib.parse.quote(styled_prompt, safe="")
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=768&height=768"

    for attempt in range(1, 4):
        elapsed = time.time() - _last_pollinations_ts
        if _last_pollinations_ts > 0 and elapsed < POLLINATIONS_COOLDOWN_SECONDS:
            wait_s = int(POLLINATIONS_COOLDOWN_SECONDS - elapsed) + 1
            notify(f"Waiting {wait_s}s for free image API cooldown...")
            time.sleep(wait_s)

        try:
            _last_pollinations_ts = time.time()
            response = requests.get(url, timeout=60)
            if response.status_code == 402:
                notify(f"Attempt {attempt}: Image API free-tier cooldown hit (402). Waiting {POLLINATIONS_COOLDOWN_SECONDS}s...")
                time.sleep(POLLINATIONS_COOLDOWN_SECONDS)
                continue
            if response.status_code != 200:
                notify(f"Attempt {attempt}: Image API returned HTTP {response.status_code}, retrying...")
                time.sleep(5)
                continue

            content_type = (response.headers.get("content-type") or "").lower()
            if content_type and not content_type.startswith("image/"):
                notify(f"Attempt {attempt}: Non-image response '{content_type}', retrying...")
                time.sleep(5)
                continue

            with Image.open(io.BytesIO(response.content)) as img:
                img.load()
                img.convert("RGB").save(filename, format="PNG")
            return filename
        except Exception as e:
            notify(f"Attempt {attempt}: Image generation warning: {e}")
            time.sleep(4)

    notify("External image API unavailable; rendering local storyboard fallback frame.")
    return _render_fallback_storyboard(prompt, filename)


def generate_video(image_path, output_path="output_video.mp4", duration=5, fps=24, zoom_amount=0.15):
    """
    Ken Burns effect: converts a static image into a smooth zoom-in MP4 clip locally.
    """
    resample_filter = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)

    with Image.open(image_path) as src:
        img = src.convert("RGB")
        # Ensure even dimensions for libx264 yuv420p compatibility
        w = img.width if img.width % 2 == 0 else img.width - 1
        h = img.height if img.height % 2 == 0 else img.height - 1
        if (w, h) != img.size:
            img = img.resize((w, h), resample_filter)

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
    result = analyze_video(
        video["url"],
        fallback_title=video.get("title", ""),
        fallback_description=video.get("description", ""),
    )
    if not result:
        report(f"Video {index} skipped — Gemini returned no valid analysis.")
        return None

    result["source_title"] = video.get("title", "")
    result["source_url"] = video.get("url", "")

    json_filename = f"output_{index}.json"
    with open(json_filename, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    report(f"Saved script & metadata: {json_filename}")

    image_filename = f"generated_image_{index}.png"
    image_path = generate_image(
        result["image_prompt"],
        filename=image_filename,
        status_callback=progress_callback,
    )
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
