"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { chunks, isHindi, speakable } from "./speech";

const KEY = "genie-speaks";
const never = () => () => {};

function say(text: string) {
  const synth = window.speechSynthesis;
  const lang = isHindi(text) ? "hi-IN" : "en-IN";
  const voices = synth.getVoices().filter((v) => v.lang.replace("_", "-").startsWith(lang.slice(0, 2)));
  const voice = voices.find((v) => v.lang.replace("_", "-") === lang) ?? voices[0];
  synth.cancel();
  for (const part of chunks(speakable(text))) {
    const u = new SpeechSynthesisUtterance(part);
    u.lang = lang;
    if (voice) u.voice = voice;
    synth.speak(u);
  }
}

/**
 * Reads replies aloud with the browser's own voices. Off until the user turns it on or speaks to Genie;
 * once they turn it off, using the microphone does not turn it back on.
 */
export function useSpeech() {
  const supported = useSyncExternalStore(never, () => "speechSynthesis" in window, () => false);
  const [on, setOn] = useState(false);
  const stop = useCallback(() => { if ("speechSynthesis" in window) window.speechSynthesis.cancel(); }, []);
  useEffect(() => stop, [stop]);

  const turn = useCallback((next: boolean) => {
    setOn(next);
    try { localStorage.setItem(KEY, next ? "on" : "off"); } catch { /* private mode: the choice lasts for this page */ }
    if (!next) stop();
  }, [stop]);

  /** The user is about to talk: go quiet so the microphone doesn't hear Genie, and answer aloud. */
  const listenFirst = useCallback(() => {
    stop();
    if (!supported) return;
    let refused = false;
    try { refused = localStorage.getItem(KEY) === "off"; } catch { /* no saved choice */ }
    if (refused || on) return;
    setOn(true);
    window.speechSynthesis.speak(new SpeechSynthesisUtterance("")); // iPhones only allow speech first started by a tap
  }, [on, stop, supported]);

  return { supported, on, turn, say, stop, listenFirst };
}
