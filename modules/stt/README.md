# stt

Speech to text. Outside the core: the pipeline only ever takes text.

| File | What it is |
| --- | --- |
| `interface.py` | The `SpeechToText` protocol |
| `fake.py` | The stand-in: returns the text it was given |

The prototype's web page uses the browser's recognizer (M3). The app uses Android's.
