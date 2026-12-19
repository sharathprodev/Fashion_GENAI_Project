# AI Fashion Stylist

A Python desktop app that acts as your personal stylist. Stand in front of your webcam, ask a question out loud, and Gemini looks at your outfit and answers on screen and aloud: outfit feedback, colour matching, whether pieces go together, and a short suggestion.

## Requirements

- Python 3.10 or later, with Tkinter
- Webcam, microphone, speakers and internet access
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
- Linux: `sudo apt install python3-tk portaudio19-dev espeak-ng`
- macOS: `brew install portaudio`

## Setup

```bash
pip install -r requirements.txt
```

Set your API key (never commit it):

```bash
# macOS / Linux
export GEMINI_API_KEY="your-key"

# Windows PowerShell
$env:GEMINI_API_KEY="your-key"
```

## Run

```bash
python vision_assistant.py
```

Stand back so the camera can see your outfit. Click **Ask the Stylist**, wait for "Listening...", then speak. For example:

- "How does this outfit look?"
- "Do these colours go together?"
- "Would this work for a job interview?"
- "What shoes should I wear with this?"

The default model is `gemini-3.8-flash`. To use another, set `GEMINI_MODEL`.

## Privacy

Each question sends one webcam image to Google's Gemini API. Your recorded audio is sent to Google's speech recognition service. Do not point the camera at sensitive information or at people who have not consented.