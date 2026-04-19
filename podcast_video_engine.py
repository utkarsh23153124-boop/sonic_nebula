import os
import re
import asyncio
import edge_tts
import nest_asyncio

# Force allow nested event loops (useful in FastAPI + Notebooks)
nest_asyncio.apply()

class VideoPodcastEngine:
    def __init__(self):
        self.CHARACTER_VOICES = {
            "Alex":   "en-US-GuyNeural",
            "Sam":    "en-US-AvaNeural",
            "Expert": "en-GB-ThomasNeural",
            "Host":   "en-US-EmmaNeural",
        }

    def parse_dialogue(self, script_text: str):
        """
        Parses lines like:
        [Alex]: Some text [Visual: A description]
        """
        pattern = r"\[(Alex|Sam|Expert|Host)\]:\s*(.*?)\s*\[Visual:\s*(.*?)\]"
        segments = re.findall(pattern, script_text, re.DOTALL)
        return [
            {"speaker": spk, "text": txt.strip(), "visual_prompt": vis.strip()}
            for spk, txt, vis in segments
        ]

    async def _generate_audio(self, text: str, speaker: str, output_path: str):
        voice = self.CHARACTER_VOICES.get(speaker, "en-US-GuyNeural")
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(output_path)

    async def build_video(self, script_text: str, output_video_path: str = "podcast_video.mp4"):
        # Import here to avoid issues if moviepy is not installed
        try:
            from moviepy import (
                ImageClip, AudioFileClip, concatenate_videoclips,
                TextClip, CompositeVideoClip, ColorClip
            )
        except ImportError:
            from moviepy.editor import (
                ImageClip, AudioFileClip, concatenate_videoclips,
                TextClip, CompositeVideoClip, ColorClip
            )

        print(">> Starting Video Production...")
        segments = self.parse_dialogue(script_text)

        if not segments:
            print("!! Could not parse script. Make sure format is: [Speaker]: text [Visual: desc]")
            return None

        temp_dir = os.path.join(os.path.dirname(output_video_path), "temp_video_assets")
        os.makedirs(temp_dir, exist_ok=True)

        clips = []
        for i, seg in enumerate(segments):
            print(f"-- Segment {i+1}/{len(segments)}: [{seg['speaker']}]")

            audio_path = os.path.join(temp_dir, f"audio_{i}.mp3")
            await self._generate_audio(seg["text"], seg["speaker"], audio_path)

            # Load audio
            audio_clip = AudioFileClip(audio_path)
            duration = audio_clip.duration

            # Dynamic Image Generation via Pollinations AI
            image_path = os.path.join(temp_dir, f"img_{i}.jpg")
            import urllib.parse
            import urllib.request
            prompt_encoded = urllib.parse.quote(seg["visual_prompt"])
            image_url = f"https://image.pollinations.ai/prompt/{prompt_encoded}?width=1280&height=720&nologo=true"
            
            print(f"      Downloading image: {seg['visual_prompt']}")
            try:
                # Add User-Agent header to avoid 403 Forbidden
                req = urllib.request.Request(image_url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req) as response, open(image_path, 'wb') as out_file:
                    import shutil
                    shutil.copyfileobj(response, out_file)
                
                try:
                    bg_clip = ImageClip(image_path).with_duration(duration)
                except AttributeError:
                    bg_clip = ImageClip(image_path).set_duration(duration)
            except Exception as e:
                print(f"      !! Image failed ({e}), falling back to color.")
                bg_color = (25, 25, 50) if seg["speaker"] == "Alex" else (45, 20, 55)
                try:
                    bg_clip = ColorClip(size=(1280, 720), color=bg_color).with_duration(duration)
                except AttributeError:
                    bg_clip = ColorClip(size=(1280, 720), color=bg_color).set_duration(duration)

            # Try to add text overlays
            try:
                def make_text(txt, fontsize, color, pos, method="label"):
                    try:
                        # MoviePy v2 style
                        tc = TextClip(
                            text=txt, font_size=fontsize, color=color,
                            font="Arial", method=method,
                        ).with_duration(duration).with_position(pos)
                    except TypeError:
                        # MoviePy v1 style
                        tc = TextClip(
                            txt, fontsize=fontsize, color=color,
                            font="Arial-Bold", method=method,
                        ).set_duration(duration).set_position(pos)
                    return tc

                speaker_badge = make_text(
                    f"[{seg['speaker'].upper()}]",
                    fontsize=28, color="gold", pos=(50, 40)
                )
                main_text = make_text(
                    seg["text"][:120] + ("..." if len(seg["text"]) > 120 else ""),
                    fontsize=38, color="white", pos="center", method="caption"
                )
                scene_label = make_text(
                    f"SCENE: {seg['visual_prompt']}",
                    fontsize=20, color="#888888", pos=("center", 640)
                )

                # Compose
                try:
                    video_seg = CompositeVideoClip(
                        [bg_clip, speaker_badge, main_text, scene_label]
                    ).with_audio(audio_clip)
                except AttributeError:
                    video_seg = CompositeVideoClip(
                        [bg_clip, speaker_badge, main_text, scene_label]
                    ).set_audio(audio_clip)

            except Exception as e:
                print(f"!! Text overlay failed (ImageMagick may be missing): {e}")
                try:
                    video_seg = bg_clip.with_audio(audio_clip)
                except AttributeError:
                    video_seg = bg_clip.set_audio(audio_clip)

            clips.append(video_seg)

        print(f">> Stitching {len(clips)} segments...")
        final_video = concatenate_videoclips(clips, method="compose")
        final_video.write_videofile(output_video_path, fps=24, codec="libx264", audio_codec="aac")

        # Cleanup temp
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)
        print(f">> Video saved: {output_video_path}")
        return output_video_path
