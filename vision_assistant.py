"""AI Fashion Stylist: ask a spoken question about your outfit and get styling feedback from your webcam."""

import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox

import cv2
import pyttsx3
import speech_recognition as sr
from google import genai
from google.genai import types
from PIL import Image, ImageTk

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
SYSTEM_PROMPT = (
    "You are a friendly personal stylist looking at the person through their "
    "webcam. Answer their question about what they are wearing: give honest "
    "outfit feedback, say whether the colours match and whether the pieces go "
    "together, and end with one short, practical suggestion. If you cannot see "
    "the outfit clearly, say so and ask them to step back or improve the light. "
    "Comment only on the clothes and accessories, never on body shape or weight. "
    "Answer in plain text, without Markdown, in at most four short sentences, "
    "because your answer is read aloud."
)

# Queues connect the threads. Only the main thread touches Tkinter,
# and only the speech thread touches pyttsx3.
ui_queue = queue.Queue()
tts_queue = queue.Queue()


def tts_worker():
    engine = None
    try:
        if sys.platform == "win32":
            import comtypes  # installed with pyttsx3 on Windows

            comtypes.CoInitialize()
        engine = pyttsx3.init()
        engine.setProperty("rate", 165)
    except Exception as e:
        print("Text-to-speech unavailable:", e)

    while True:
        text, done = tts_queue.get()
        try:
            if engine:
                engine.say(text)
                engine.runAndWait()
        except Exception as e:
            print("Text-to-speech error:", e)
        finally:
            done.set()


def speak(text):
    """Speak and block the calling worker thread until finished."""
    done = threading.Event()
    tts_queue.put((text, done))
    done.wait()


class App:
    def __init__(self, root, client, cap):
        self.root = root
        self.client = client
        self.cap = cap
        self.frame = None
        self.recognizer = sr.Recognizer()
        self._build_ui()
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.update_camera()
        self.process_ui_queue()

    def _build_ui(self):
        bg, panel = "#1e1e1e", "#2b2b2b"
        self.root.title("AI Fashion Stylist")
        self.root.geometry("950x620")
        self.root.configure(bg=bg)

        tk.Label(self.root, text="AI Fashion Stylist",
                 font=("Segoe UI", 20, "bold"), bg=bg, fg="white").pack(pady=10)
        main = tk.Frame(self.root, bg=bg)
        main.pack(fill="both", expand=True)

        self.camera_label = tk.Label(main, bg="black")
        self.camera_label.pack(side="left", padx=20, pady=20)

        right = tk.Frame(main, bg=panel)
        right.pack(side="right", fill="y", padx=10)

        self.button = tk.Button(right, text="Ask the Stylist",
                                font=("Segoe UI", 14, "bold"), bg="#4CAF50",
                                fg="white", command=self.start_request)
        self.button.pack(pady=25)

        self.status = tk.Label(right, text="Idle", bg=panel, fg="white",
                               font=("Segoe UI", 11), wraplength=320)
        self.status.pack(pady=10)

        tk.Label(right, text="Stylist's Advice", bg=panel, fg="white",
                 font=("Segoe UI", 12)).pack(pady=5)
        self.answer_box = tk.Text(right, height=12, width=36,
                                  font=("Segoe UI", 11), wrap="word",
                                  state="disabled")
        self.answer_box.pack(pady=5, padx=5)

    # ----- Main thread -----
    def update_camera(self):
        ok, frame = self.cap.read()
        if ok:
            self.frame = frame
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = ImageTk.PhotoImage(Image.fromarray(rgb).resize((520, 390)))
            self.camera_label.image = image  # keep a reference
            self.camera_label.configure(image=image)
        self.root.after(30, self.update_camera)

    def process_ui_queue(self):
        # Reschedule first: a message box below blocks until dismissed.
        self.root.after(100, self.process_ui_queue)
        while not ui_queue.empty():
            kind, value = ui_queue.get()
            if kind == "status":
                self.status.config(text=value)
            elif kind == "answer":
                self.answer_box.config(state="normal")
                self.answer_box.delete("1.0", tk.END)
                self.answer_box.insert(tk.END, value)
                self.answer_box.config(state="disabled")
            elif kind == "error":
                messagebox.showerror("Error", value)
            elif kind == "ready":
                self.button.config(state="normal")

    def start_request(self):
        self.button.config(state="disabled")
        threading.Thread(target=self.handle_request, daemon=True).start()

    def close(self):
        self.cap.release()
        self.root.destroy()

    # ----- Worker thread -----
    def listen_question(self):
        ui_queue.put(("status", "Get ready..."))
        speak("Please ask your question")  # finish before opening the mic
        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                ui_queue.put(("status", "Listening..."))
                audio = self.recognizer.listen(source, timeout=6,
                                               phrase_time_limit=10)
            ui_queue.put(("status", "Transcribing..."))
            return self.recognizer.recognize_google(audio)
        except sr.WaitTimeoutError:
            message = "I did not hear anything"
        except sr.UnknownValueError:
            message = "Sorry, I did not understand"
        except sr.RequestError as e:
            print("Speech service error:", e)
            message = "The speech service is unreachable"
        except Exception as e:
            print("Microphone error:", e)
            message = "Microphone error"
        ui_queue.put(("status", message))
        speak(message)
        return None

    def handle_request(self):
        try:
            question = self.listen_question()
            if not question:
                return

            # Capture now, so the image matches the moment of the question.
            frame = self.frame
            if frame is None:
                raise RuntimeError("Camera not ready")
            ok, buffer = cv2.imencode(".jpg", frame)
            if not ok:
                raise RuntimeError("Could not encode the camera image")

            ui_queue.put(("status", f"You said: {question}\nAI is analyzing..."))
            response = self.client.models.generate_content(
                model=MODEL,
                contents=[
                    types.Part.from_bytes(data=buffer.tobytes(),
                                          mime_type="image/jpeg"),
                    question,
                ],
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT),
            )
            answer = response.text or "No response"

            ui_queue.put(("answer", answer))
            ui_queue.put(("status", "Speaking answer..."))
            speak(answer)
            ui_queue.put(("status", "Done"))
        except Exception as e:
            ui_queue.put(("status", "Request failed"))
            ui_queue.put(("error", str(e)))
        finally:
            ui_queue.put(("ready", None))


def main():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        sys.exit("Set the GEMINI_API_KEY environment variable first.")

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        sys.exit("Could not open the camera.")

    threading.Thread(target=tts_worker, daemon=True).start()
    root = tk.Tk()
    App(root, genai.Client(api_key=api_key), cap)
    root.mainloop()


if __name__ == "__main__":
    main()