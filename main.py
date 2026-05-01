import os
import threading
import requests
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.utils import get_color_from_hex
from plyer import tts, stt

try:
    from android.permissions import request_permissions, Permission
    request_permissions([Permission.RECORD_AUDIO, Permission.INTERNET])
    IS_ANDROID = True
except Exception:
    IS_ANDROID = False

Window.clearcolor = get_color_from_hex("#0a0a0f")

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "PASTE_YOUR_KEY_HERE")

SYSTEM_PROMPT = """You are J.A.R.V.I.S. — a sophisticated AI assistant inspired by Iron Man.
- Always respond in the SAME language the user spoke
- Keep responses SHORT — 1-2 sentences max
- Use "sir" or "אדוני" occasionally
- Add dry humor when appropriate
"""

history = []


def ask_jarvis(user_input: str) -> str:
    history.append({"role": "user", "parts": [{"text": user_input}]})
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GOOGLE_API_KEY}"
    body = {
        "contents": [{
            "role": "user",
            "parts": [{"text": SYSTEM_PROMPT + "\n\nConversation:\n" +
                "\n".join(f"{'User' if m['role']=='user' else 'JARVIS'}: {m['parts'][0]['text']}"
                          for m in history)}]
        }]
    }
    try:
        r = requests.post(url, json=body, timeout=15)
        reply = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        reply = f"שגיאה: {e}"
    history.append({"role": "model", "parts": [{"text": reply}]})
    return reply


def speak_text(text: str):
    try:
        tts.speak(text)
    except Exception:
        pass


class ChatBubble(Label):
    pass


class JarvisUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.padding = [16, 16]
        self.spacing = 10
        self._build()

    def _build(self):
        # Title
        title = Label(
            text="J.A.R.V.I.S.",
            font_size="28sp",
            bold=True,
            color=get_color_from_hex("#00d4ff"),
            size_hint_y=None,
            height=50,
        )
        self.add_widget(title)

        self.status = Label(
            text="● מערכת מוכנה",
            font_size="14sp",
            color=get_color_from_hex("#00ff88"),
            size_hint_y=None,
            height=30,
        )
        self.add_widget(self.status)

        # Chat scroll
        scroll = ScrollView()
        self.chat_layout = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=8,
            padding=[8, 8],
        )
        self.chat_layout.bind(minimum_height=self.chat_layout.setter("height"))
        scroll.add_widget(self.chat_layout)
        self.add_widget(scroll)
        self.scroll = scroll

        # Input row
        input_row = BoxLayout(size_hint_y=None, height=50, spacing=8)
        self.text_input = TextInput(
            hint_text="כתוב הודעה...",
            multiline=False,
            background_color=get_color_from_hex("#050510"),
            foreground_color=get_color_from_hex("#c8e8ff"),
            hint_text_color=get_color_from_hex("#336677"),
            font_size="14sp",
        )
        self.text_input.bind(on_text_validate=lambda x: self._send_text())
        input_row.add_widget(self.text_input)

        send_btn = Button(
            text="שלח",
            size_hint_x=None,
            width=80,
            background_color=get_color_from_hex("#003355"),
            color=get_color_from_hex("#00d4ff"),
            font_size="14sp",
        )
        send_btn.bind(on_press=lambda x: self._send_text())
        input_row.add_widget(send_btn)
        self.add_widget(input_row)

        # Mic button
        self.mic_btn = Button(
            text="🎤  התחל שיחה",
            size_hint_y=None,
            height=60,
            background_color=get_color_from_hex("#001a33"),
            color=get_color_from_hex("#00d4ff"),
            font_size="16sp",
            bold=True,
        )
        self.mic_btn.bind(on_press=lambda x: self._toggle_listen())
        self.add_widget(self.mic_btn)

        self.listening = False
        self._add_message("🤖 JARVIS", "שלום אדוני. מערכת JARVIS מופעלת.", "#00d4ff")
        Clock.schedule_once(lambda dt: speak_text("שלום אדוני. מערכת JARVIS מופעלת."), 0.5)

    def _add_message(self, sender: str, text: str, color: str):
        lbl = Label(
            text=f"[b]{sender}[/b]\n{text}",
            markup=True,
            color=get_color_from_hex(color),
            font_size="14sp",
            size_hint_y=None,
            halign="right" if "אתה" in sender else "left",
            text_size=(Window.width - 48, None),
        )
        lbl.bind(texture_size=lambda inst, val: setattr(inst, "height", val[1] + 16))
        self.chat_layout.add_widget(lbl)
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.1)

    def _set_status(self, text: str, color: str = "#00ff88"):
        def _update(dt):
            self.status.text = f"● {text}"
            self.status.color = get_color_from_hex(color)
        Clock.schedule_once(_update, 0)

    def _toggle_listen(self):
        if self.listening:
            self.listening = False
            self.mic_btn.text = "🎤  התחל שיחה"
            self._set_status("מערכת מוכנה")
        else:
            self.listening = True
            threading.Thread(target=self._listen_loop, daemon=True).start()

    def _listen_loop(self):
        while self.listening:
            self._listen_once()

    def _listen_once(self):
        self._set_status("מאזין...", "#ff4444")
        Clock.schedule_once(lambda dt: setattr(self.mic_btn, "text", "⏹  עצור"), 0)
        try:
            result = stt.listen(language="he-IL", timeout=8)
            if not result:
                result = stt.listen(language="en-US", timeout=8)
        except Exception:
            self._set_status("לא הצלחתי לשמוע", "#ffaa00")
            return

        if not result:
            return

        Clock.schedule_once(lambda dt: self._add_message("👤 אתה", result, "#88ccff"), 0)
        self._set_status("JARVIS חושב...", "#ffcc00")

        reply = ask_jarvis(result)

        Clock.schedule_once(lambda dt: self._add_message("🤖 JARVIS", reply, "#00d4ff"), 0)
        self._set_status("JARVIS מדבר...", "#00d4ff")
        speak_text(reply)
        if self.listening:
            self._set_status("מאזין...", "#ff4444")

    def _send_text(self):
        text = self.text_input.text.strip()
        if not text:
            return
        self.text_input.text = ""
        self._add_message("👤 אתה", text, "#88ccff")
        threading.Thread(target=self._process_text, args=(text,), daemon=True).start()

    def _process_text(self, text: str):
        self._set_status("JARVIS חושב...", "#ffcc00")
        reply = ask_jarvis(text)
        Clock.schedule_once(lambda dt: self._add_message("🤖 JARVIS", reply, "#00d4ff"), 0)
        self._set_status("JARVIS מדבר...", "#00d4ff")
        speak_text(reply)
        self._set_status("מערכת מוכנה")


class JarvisApp(App):
    def build(self):
        self.title = "J.A.R.V.I.S."
        return JarvisUI()


if __name__ == "__main__":
    JarvisApp().run()
