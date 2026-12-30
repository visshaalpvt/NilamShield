# Voice intake: model research, 26 December 2026
From model cards and third-party pages. Nothing here was downloaded or run.

| Job | Candidate | Licence | Fit and limits |
|---|---|---|---|
| Speech to text | AI4Bharat IndicConformer 600M | MIT, gated download | 22 Indian languages, no English. Caller must give the language. int8 copy about 0.9 GB, runs on CPU |
| Speech to text | Whisper large-v3 / turbo | MIT | Covers English and detects language; about 10 / 6 GB VRAM; weak stock Tamil |
| Language ID | SpeechBrain VoxLingua107 ECAPA | Apache 2.0 | Small. Code-mixed audio gets one label |
| Speech output | Indic Parler-TTS | Apache 2.0, gated | 20 Indic languages and English, about 3.8 GB |
| Speech output | IndicF5 | MIT | Clones a reference voice, so needs a consented clip; about 1.4 GB |
| Speech output | Indic-Speak | Indic Open Model License, attribution | Gated; review terms first |
| Extraction | Rules plus fixed lists | n/a | Recommended first |
| Extraction | Qwen or Gemma 4 small, Sarvam-30B | Apache 2.0 | Only if rules fail; Sarvam-30B needs about 24 GB VRAM quantised |

Tamil WER on FLEURS as reported by another model's authors: IndicConformer 25.5%, Whisper large-v3 48.6%. Roughly one word in four is wrong on read speech; expect worse for field speech (untested).

## Proposed prototype
Record -> language ID -> IndicConformer (Indian languages) or Whisper turbo (English or low ID confidence) -> show transcript -> rules fill draft fields -> farmer confirms each one -> existing intake API.
Start with recorded prompts for questions instead of TTS. Tamil-English mixing is the main unknown.

## Test before choosing
30 to 50 consented Tamil clips, including mixed speech, noise, survey numbers read aloud and names. Measure language ID accuracy, WER and per-field correctness.
