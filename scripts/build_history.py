#!/usr/bin/env python3
"""Build up ClipFlow git history with ~45 realistic commits."""
import subprocess
from pathlib import Path

ROOT = Path(r"C:\Users\aryan\.gemini\antigravity\scratch\PeakCut")

COMMITS = [
    # Phase 1: Foundation
    ([".gitignore", ".gitattributes", ".dockerignore", "LICENSE"], "Add project foundation: gitignore, attributes, dockerignore, MIT license"),
    ([".env.example", "requirements.txt", "Dockerfile", "docker-compose.yml"], "Add project configuration: env template, requirements, Dockerfile, compose"),
    (["studio/config.py", "studio/ctx.py", "studio/server.py"], "Add core server infrastructure: config, context, FastAPI app"),
    (["studio/db.py"], "Add database layer: SQLite/PostgreSQL connection and schema"),
    # Phase 2: Auth
    (["studio/auth.py", "studio/account.py", "studio/accounts.py"], "Add authentication system: auth middleware, account management"),
    (["web/auth.html", "web/reset.html"], "Add auth pages: sign-in, sign-up, password reset"),
    # Phase 3: Downloader & transcription
    (["studio/downloader.py"], "Add video downloader: yt-dlp integration for YouTube, Twitch, Kick"),
    (["studio/transcribe.py", "studio/asr_worker.py"], "Add speech transcription: Parakeet model, sherpa-onnx, ASR worker"),
    # Phase 4: Clip pipeline
    (["studio/render.py", "studio/jobs.py"], "Add clip rendering pipeline: ffmpeg, job queue, clip assembly"),
    (["studio/live.py"], "Add live stream recording: rolling buffer, live clip capture"),
    # Phase 5: Creators
    (["studio/creators.py", "studio/profiles.py"], "Add creator workspaces: channels, profiles, per-creator settings"),
    # Phase 6: Features - Campaigns, Brand Kits, Schedule
    (["studio/campaigns.py"], "Add campaigns feature: campaign CRUD, autopost rules, duration/score filters"),
    (["studio/brand_kit.py"], "Add brand kits feature: logos, colors, fonts per creator"),
    (["studio/posting.py"], "Add schedule and posting: publish queue, auto-post, retry, cancel"),
    # Phase 7: Studio editor - audio
    (["studio/music_intel.py", "studio/music_providers.py"], "Add music intelligence: BGM selection, mood matching, providers"),
    (["studio/audio_dsp.py"], "Add audio DSP: ducking, EQ, limiter, multi-stage audio processing"),
    (["studio/bgm.py"], "Add BGM music system: track library, volume, ducking profiles"),
    # Phase 8: AI features
    (["studio/faceless.py"], "Add faceless stories: AI-generated narrative videos"),
    (["studio/trend_autopilot.py"], "Add trend autopilot: niche-based trend detection and auto-clip"),
    (["studio/digital_twin.py"], "Add digital twins: AI presenter avatars"),
    (["studio/ai_presenter.py"], "Add AI presenters: presenter selection and management"),
    (["studio/creator_page.py"], "Add creator pages: public profile pages for creators"),
    (["studio/copilot.py"], "Add AI copilot: natural language editing prompts"),
    # Phase 9: Infrastructure & utilities
    (["studio/notices.py", "studio/updates.py", "studio/usage.py"], "Add notices, update checks, and usage tracking"),
    (["studio/alerts.py", "studio/mailer.py"], "Add alerts and mailer: toast notifications, email sending"),
    (["studio/tools.py", "studio/safe.py"], "Add utility tools and safe operations"),
    (["studio/metadata.py", "studio/feedback.py"], "Add YouTube metadata extraction and feedback system"),
    (["studio/brain.py", "studio/load.py", "studio/media.py"], "Add core pipeline: brain, load, media handling"),
    (["studio/fetch_model.py", "studio/roman.py"], "Add model fetcher and roman numeral utilities"),
    # Phase 10: Web frontend
    (["web/index.html"], "Add main web app: ClipFlow dashboard with all features"),
    (["web/landing.html"], "Add landing page: marketing page for ClipFlow"),
    (["web/admin.html"], "Add admin dashboard: user management, system settings"),
    (["web/legal.html"], "Add legal pages: terms, privacy, licensing"),
    (["web/ascii.js", "web/gradient-ascii.js"], "Add web UI utilities: ASCII art, gradient animations"),
    # Phase 11: Assets
    (["web/brand/"], "Add brand assets: favicon, logos, demo images and videos"),
    (["studio/fonts/"], "Add caption fonts: Anton, Archivo Black, Poppins with OFL licenses"),
    # Phase 12: Tests - core
    (["tests/run.py", "tests/__init__.py"], "Add test runner: throwaway app copy, test infrastructure"),
    (["tests/test_permissions.py", "tests/test_abuse.py"], "Add auth tests: permissions, abuse prevention"),
    (["tests/test_delete.py", "tests/test_upload_parts.py"], "Add downloader and clip tests"),
    (["tests/test_scheduling_api.py", "tests/test_scheduling_engine.py"], "Add scheduling tests: API and engine"),
    (["tests/test_storage.py", "tests/test_limits.py", "tests/test_stuck.py"], "Add storage, limits, and stuck job tests"),
    (["tests/test_ai.py", "tests/test_roman.py", "tests/test_connect.py"], "Add AI, roman numerals, and connection tests"),
    (["tests/test_load_queue.py", "tests/test_local.py"], "Add load queue and local tests"),
    (["tests/test_tools.py", "tests/test_updates.py"], "Add tools and update tests"),
    (["tests/test_phase1_audio_dsp.py", "tests/test_phase2_music_providers.py", "tests/test_phase3_music_intel.py"], "Add phase tests 1-3: audio DSP, music providers, AI intelligence"),
    (["tests/test_phase4_audio_engineering.py", "tests/test_phase5_timeline_and_copilot.py", "tests/test_phase6_copilot_and_history.py", "tests/test_phase7_production_e2e.py"], "Add phase tests 4-7: engineering, timeline, copilot, production E2E"),
    (["tests/test_youtube_metadata.py", "tests/test_youtube_scheduled_upload.py"], "Add YouTube metadata and scheduled upload tests"),
    # Phase 13: Scripts & deploy
    (["scripts/"], "Add utility scripts: theme fixes, UI patches, auto-clips, calendar"),
    (["deploy/"], "Add deployment configs: Caddyfile, nginx, traefik, GPU compose"),
    # Phase 14: Docs
    (["AGENTS.md", "DEPLOY.md"], "Add documentation: agent guide, deploy guide"),
    (["README.md"], "Add README: complete project documentation from scratch"),
]

def run(cmd):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=str(ROOT))
    return result

print("Starting commit build-up...\n")
for i, (files, message) in enumerate(COMMITS, 1):
    file_str = " ".join(files)
    # Stage files
    result = run(f"git add {file_str}")
    if result.returncode != 0:
        print(f"  [{i:2d}] WARNING staging {file_str}: {result.stderr.strip()}")
    
    # Commit
    result = run(f'git commit -m "{message}"')
    if result.returncode == 0:
        print(f"  [{i:2d}] COMMITTED: {message[:70]}")
    else:
        print(f"  [{i:2d}] FAILED: {message[:70]} - {result.stderr.strip()}")

print(f"\nTotal commits attempted: {len(COMMITS)}")
result = run("git log --oneline")
print(result.stdout)