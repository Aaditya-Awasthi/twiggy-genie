"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowUp, Mic, MicOff, Square, Volume2, VolumeX } from "lucide-react";
import { api } from "@/lib/api";
import { useSpeech, type VoiceLang } from "@/hooks/useSpeech";

interface Props {
  token: string;
  busy: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
  /** Genie's latest reply, read aloud when voice replies are on. */
  lastReply: string;
  replyKey: string;
}

export function Composer({ token, busy, onSend, onStop, lastReply, replyKey }: Props) {
  const [text, setText] = useState("");
  const [lang, setLang] = useState<VoiceLang>("en-IN");
  const [talkBack, setTalkBack] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);
  const spokenFor = useRef<string>("");

  const speech = useSpeech(
    lang,
    (heard) => onSend(heard),
    (audio, language) => api.transcribe(token, audio, language),
  );

  // autosize
  useEffect(() => {
    const el = area.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }, [text]);

  // read each finished reply aloud, once
  useEffect(() => {
    if (!talkBack || busy || !lastReply || spokenFor.current === replyKey) return;
    spokenFor.current = replyKey;
    speech.speak(lastReply);
  }, [talkBack, busy, lastReply, replyKey, speech]);

  const submit = () => {
    const value = text.trim();
    if (!value || busy) return;
    onSend(value);
    setText("");
  };

  return (
    <div className="px-3 pb-3 sm:px-5 sm:pb-4">
      {speech.error && <p className="mb-1.5 px-2 text-xs text-berry-400">{speech.error}</p>}
      <div className="glass flex items-end gap-2 rounded-[28px] p-2 pl-4 transition focus-within:border-gold-300/50">
        <textarea
          ref={area}
          value={speech.listening ? speech.interim : speech.transcribing ? "Understanding your voice…" : text}
          readOnly={speech.listening || speech.transcribing}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
          rows={1}
          placeholder={speech.listening ? "Listening…" : "Tell Genie what you're craving…"}
          aria-label="Message to Genie"
          className="scroll-thin max-h-36 min-h-[40px] flex-1 resize-none bg-transparent py-2 text-[15px] text-frost-50 outline-none placeholder:text-frost-300/50"
        />

        {speech.supported && (
          <>
            <button
              type="button"
              onClick={() => setLang((l) => (l === "en-IN" ? "hi-IN" : "en-IN"))}
              title="Voice language"
              aria-label={`Voice language: ${lang === "en-IN" ? "English" : "Hindi"}. Click to switch.`}
              className="focus-ring hidden h-10 shrink-0 items-center rounded-full px-2 text-[11px] font-extrabold text-frost-300 transition hover:bg-white/10 sm:flex"
            >
              {lang === "en-IN" ? "EN" : "हि"}
            </button>
            <button
              type="button"
              onClick={() => {
                setTalkBack((v) => !v);
                speech.silence();
              }}
              aria-pressed={talkBack}
              aria-label="Read Genie's replies aloud"
              title="Read replies aloud"
              className={`focus-ring hidden h-10 w-10 shrink-0 items-center justify-center rounded-full transition sm:flex ${
                talkBack ? "bg-gold-400/20 text-gold-300" : "text-frost-300 hover:bg-white/10"
              }`}
            >
              {talkBack ? <Volume2 size={18} /> : <VolumeX size={18} />}
            </button>
            <button
              type="button"
              onClick={speech.listening ? speech.stop : speech.start}
              disabled={busy || speech.transcribing}
              aria-label={speech.listening ? "Stop listening" : "Speak your order"}
              title="Speak your order"
              className={`focus-ring flex h-10 w-10 shrink-0 items-center justify-center rounded-full transition disabled:opacity-40 ${
                speech.listening ? "animate-pulsering bg-berry-500 text-white" : "text-frost-200 hover:bg-white/10"
              }`}
            >
              {speech.listening ? <MicOff size={18} /> : <Mic size={18} />}
            </button>
          </>
        )}

        {busy ? (
          <button
            type="button"
            onClick={onStop}
            aria-label="Stop"
            className="focus-ring flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white/15 text-white transition hover:bg-white/25"
          >
            <Square size={14} fill="currentColor" />
          </button>
        ) : (
          <button
            type="button"
            onClick={submit}
            disabled={!text.trim()}
            aria-label="Send"
            className="btn-gold focus-ring !h-10 !w-10 shrink-0 !p-0"
          >
            <ArrowUp size={18} strokeWidth={2.8} />
          </button>
        )}
      </div>
      <p className="mt-1.5 text-center text-[11px] text-frost-300/50">
        Genie always shows your order for approval before anything is placed.
      </p>
    </div>
  );
}
