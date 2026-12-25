"use client";

import { useCallback, useEffect, useRef, useState } from "react";

interface RecognitionResultList {
  length: number;
  [index: number]: { isFinal: boolean; 0: { transcript: string } };
}
interface RecognitionEvent {
  resultIndex: number;
  results: RecognitionResultList;
}
interface Recognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((e: RecognitionEvent) => void) | null;
  onend: (() => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}
type RecognitionCtor = new () => Recognition;

function recognitionCtor(): RecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: RecognitionCtor;
    webkitSpeechRecognition?: RecognitionCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

const canRecord = () =>
  typeof navigator !== "undefined" &&
  Boolean(navigator.mediaDevices?.getUserMedia) &&
  typeof MediaRecorder !== "undefined";

export type VoiceLang = "en-IN" | "hi-IN";

const MAX_RECORD_MS = 20000;
// Errors that mean the browser's own speech service cannot be used (common in Brave, Chromium
// builds and some networks). We then record the clip and let the server transcribe it.
const SERVICE_ERRORS = new Set(["network", "service-not-allowed", "language-not-supported"]);

const stripMarkdown = (text: string) =>
  text
    .replace(/[*_`#>]/g, "")
    .replace(/^\s*[-•]\s+/gm, "")
    .replace(/\s+/g, " ")
    .trim();

/**
 * Voice in and out. Input tries the browser's speech recognition first (live words as you speak)
 * and falls back to recording a clip that the server transcribes. Output is speech synthesis.
 */
export function useSpeech(
  lang: VoiceLang,
  onFinal: (text: string) => void,
  transcribe: (audio: Blob, lang: "en" | "hi") => Promise<string>,
) {
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState<string | null>(null);
  const recognition = useRef<Recognition | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const stopTimer = useRef<number | null>(null);
  const useServer = useRef(false);
  const onFinalRef = useRef(onFinal);
  const transcribeRef = useRef(transcribe);

  useEffect(() => {
    onFinalRef.current = onFinal;
    transcribeRef.current = transcribe;
  });
  useEffect(() => {
    setSupported(recognitionCtor() !== null || canRecord());
    return () => {
      recognition.current?.abort();
      if (recorder.current && recorder.current.state !== "inactive") recorder.current.stop();
      if (stopTimer.current) window.clearTimeout(stopTimer.current);
      if (typeof window !== "undefined") window.speechSynthesis?.cancel();
    };
  }, []);

  const startRecording = useCallback(async () => {
    if (!canRecord()) {
      setError("This browser cannot record audio.");
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError("Microphone permission was denied.");
      return;
    }
    const chunks: Blob[] = [];
    const rec = new MediaRecorder(stream);
    recorder.current = rec;
    rec.ondataavailable = (e) => {
      if (e.data.size > 0) chunks.push(e.data);
    };
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      recorder.current = null;
      if (stopTimer.current) window.clearTimeout(stopTimer.current);
      setListening(false);
      const blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
      if (blob.size < 800) return; // nothing was said
      setTranscribing(true);
      try {
        const text = await transcribeRef.current(blob, lang === "hi-IN" ? "hi" : "en");
        if (text.trim()) onFinalRef.current(text.trim());
        else setError("I could not hear anything. Try again a bit closer to the mic.");
      } catch (e) {
        setError(e instanceof Error ? e.message : "Voice is not available right now.");
      } finally {
        setTranscribing(false);
      }
    };
    setError(null);
    setListening(true);
    setInterim("Listening… tap the mic again when you are done");
    rec.start();
    stopTimer.current = window.setTimeout(() => {
      if (rec.state !== "inactive") rec.stop();
    }, MAX_RECORD_MS);
  }, [lang]);

  const startBrowser = useCallback(
    (Ctor: RecognitionCtor) => {
      const rec = new Ctor();
      rec.lang = lang;
      rec.interimResults = true;
      rec.continuous = false;
      let finalText = "";
      let switchToServer = false;
      rec.onresult = (e) => {
        let partial = "";
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const chunk = e.results[i][0].transcript;
          if (e.results[i].isFinal) finalText += chunk;
          else partial += chunk;
        }
        setInterim(partial || finalText);
      };
      rec.onerror = (e) => {
        if (SERVICE_ERRORS.has(e.error) && canRecord()) {
          switchToServer = true;
        } else if (e.error === "not-allowed") {
          setError("Microphone permission was denied.");
        } else if (e.error !== "no-speech" && e.error !== "aborted") {
          setError(`Voice error: ${e.error}`);
        }
      };
      rec.onend = () => {
        recognition.current = null;
        setListening(false);
        setInterim("");
        if (switchToServer) {
          useServer.current = true; // remember for the rest of this visit
          void startRecording();
        } else if (finalText.trim()) {
          onFinalRef.current(finalText.trim());
        } else {
          setError((prev) => prev ?? "I did not catch that. Tap the mic and try again.");
        }
      };
      recognition.current = rec;
      setError(null);
      setListening(true);
      try {
        rec.start();
      } catch {
        recognition.current = null;
        setListening(false);
      }
    },
    [lang, startRecording],
  );

  const start = useCallback(() => {
    if (recognition.current || recorder.current || transcribing) return;
    const Ctor = recognitionCtor();
    if (Ctor && !useServer.current) startBrowser(Ctor);
    else void startRecording();
  }, [startBrowser, startRecording, transcribing]);

  const stop = useCallback(() => {
    recognition.current?.stop();
    if (recorder.current && recorder.current.state !== "inactive") recorder.current.stop();
  }, []);

  const speak = useCallback(
    (text: string) => {
      if (typeof window === "undefined" || !window.speechSynthesis) return;
      const clean = stripMarkdown(text);
      if (!clean) return;
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(clean);
      utterance.lang = lang;
      const voice = window.speechSynthesis.getVoices().find((v) => v.lang === lang);
      if (voice) utterance.voice = voice;
      utterance.rate = 1.02;
      window.speechSynthesis.speak(utterance);
    },
    [lang],
  );

  const silence = useCallback(() => {
    if (typeof window !== "undefined") window.speechSynthesis?.cancel();
  }, []);

  return { supported, listening, transcribing, interim, error, start, stop, speak, silence };
}
