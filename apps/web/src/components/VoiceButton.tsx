"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Mic, Square } from "lucide-react";

type Result = { isFinal: boolean; 0: { transcript: string } };
type Recognition = {
  lang: string; interimResults: boolean; continuous: boolean;
  start: () => void; stop: () => void; abort: () => void;
  onresult: ((e: { results: ArrayLike<Result> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
};
type SpeechWindow = { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition };

const engine = () => {
  const w = window as unknown as SpeechWindow;
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
};
const never = () => () => {};
const LANGUAGES = [["en-IN", "EN", "English or Hinglish"], ["hi-IN", "हि", "Hindi"]] as const;
const PROBLEMS: Record<string, string> = {
  "not-allowed": "Allow the microphone in your browser to speak to Genie.",
  "service-not-allowed": "Voice is turned off in this browser. You can type instead.",
  "audio-capture": "No microphone found. You can type instead.",
  "no-speech": "I didn't hear anything. Tap the microphone and try again.",
  network: "Voice needs an internet connection. You can type instead.",
};

type Props = { disabled: boolean; onStart: () => void; onText: (text: string) => void; onDone: () => void; onProblem: (message: string) => void };

/**
 * Speaks into the message box and never sends by itself: a misheard "yes" must not be able to place an
 * order, so the user reads the words first. Not shown in browsers without speech recognition.
 */
export default function VoiceButton({ disabled, onStart, onText, onDone, onProblem }: Props) {
  const supported = useSyncExternalStore(never, () => Boolean(engine()), () => false);
  const [lang, setLang] = useState(0);
  const [listening, setListening] = useState(false);
  const current = useRef<Recognition | null>(null);
  useEffect(() => () => current.current?.abort(), []);

  if (!supported) return null;
  const [code, short, name] = LANGUAGES[lang];

  const toggle = () => {
    if (listening) return current.current?.stop();
    const Engine = engine();
    if (!Engine) return;
    const mic = new Engine();
    mic.lang = code;
    mic.interimResults = true;
    mic.continuous = false;
    mic.onresult = (e) => onText(Array.from(e.results).map((r) => r[0].transcript).join(" ").trim());
    mic.onerror = (e) => { if (e.error !== "aborted") onProblem(PROBLEMS[e.error] ?? "Voice didn't work. You can type instead."); };
    mic.onend = () => { setListening(false); onDone(); };
    current.current = mic;
    onProblem("");
    onStart();
    try {
      mic.start();
      setListening(true);
    } catch {
      onProblem("Voice didn't start. Try again, or type instead.");
    }
  };

  return (
    <>
      <button type="button" disabled={disabled || listening} onClick={() => setLang((lang + 1) % LANGUAGES.length)}
        aria-label={`Voice language: ${name}. Change`} title={`Voice language: ${name}`}
        className="grid size-12 shrink-0 place-items-center rounded-lg border border-line font-semibold transition-colors hover:bg-panel disabled:opacity-50">
        {short}
      </button>
      <button type="button" disabled={disabled} onClick={toggle} aria-pressed={listening}
        aria-label={listening ? "Stop listening" : "Speak your message"} title={listening ? "Stop listening" : "Speak your message"}
        className={`grid size-12 shrink-0 place-items-center rounded-lg border transition-colors disabled:opacity-50 ${listening ? "border-danger bg-danger-soft text-danger" : "border-line hover:bg-panel"}`}>
        {listening ? <Square className="size-5" aria-hidden="true" /> : <Mic className="size-5" aria-hidden="true" />}
      </button>
    </>
  );
}
