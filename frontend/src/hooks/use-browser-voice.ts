import { useCallback, useEffect, useRef, useState } from "react";

interface SpeechRecognitionAlternativeLike { transcript: string }
interface SpeechRecognitionResultLike extends ArrayLike<SpeechRecognitionAlternativeLike> {
  isFinal: boolean;
}
interface SpeechRecognitionEventLike extends Event {
  resultIndex: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}
interface SpeechRecognitionLike extends EventTarget {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  processLocally?: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onspeechstart: (() => void) | null;
  onspeechend: (() => void) | null;
  onerror: ((event: Event & { error?: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
interface SpeechRecognitionConstructor {
  new(): SpeechRecognitionLike;
  available?: (options: { langs: string[]; processLocally: boolean; quality?: "dictation" }) => Promise<
    "available" | "downloadable" | "downloading" | "unavailable"
  >;
  install?: (options: { langs: string[]; quality?: "dictation" }) => Promise<boolean>;
}
interface SpeechWindow extends Window {
  SpeechRecognition?: SpeechRecognitionConstructor;
  webkitSpeechRecognition?: SpeechRecognitionConstructor;
}

const SILENCE_TIMEOUT_MS = 5_000;

export function useBrowserVoice(
  onTranscript: (text: string) => void,
  disabled: boolean,
) {
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const silenceTimer = useRef<number | null>(null);
  const finalTranscript = useRef("");
  const [listening, setListening] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [localSupport, setLocalSupport] = useState<{
    language: string;
    availability: "available" | "downloadable" | "downloading" | "unavailable";
  } | null>(null);
  const [readingReplies, setReadingReplies] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const speechWindow = typeof window === "undefined" ? undefined : window as SpeechWindow;
  const Recognition = speechWindow?.SpeechRecognition ?? speechWindow?.webkitSpeechRecognition;
  const canListen = !!Recognition;
  const canSpeak = typeof window !== "undefined" && "speechSynthesis" in window &&
    typeof SpeechSynthesisUtterance !== "undefined";

  useEffect(() => {
    if (!Recognition?.available) return;
    let cancelled = false;
    const preferred = navigator.language || "en-US";
    const languages = [...new Set([preferred, "en-US"])];
    void (async () => {
      for (const language of languages) {
        try {
          const availability = await Recognition.available!({ langs: [language], processLocally: true });
          if (cancelled) return;
          if (availability !== "unavailable") {
            setLocalSupport({ language, availability });
            return;
          }
        } catch {
          // Older implementations can expose available() without supporting its options.
        }
      }
      if (!cancelled) setLocalSupport({ language: preferred, availability: "unavailable" });
    })();
    return () => { cancelled = true; };
  }, [Recognition]);

  const stopListening = useCallback(() => {
    if (silenceTimer.current !== null) window.clearTimeout(silenceTimer.current);
    silenceTimer.current = null;
    recognitionRef.current?.stop();
  }, []);

  const startListening = useCallback((currentText: string) => {
    if (!Recognition || disabled || recognitionRef.current) return;
    setError("");
    setNotice("");
    finalTranscript.current = "";
    try {
      const recognition = new Recognition();
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = navigator.language || "en-US";
      const clearSilenceTimer = () => {
        if (silenceTimer.current !== null) window.clearTimeout(silenceTimer.current);
        silenceTimer.current = null;
      };
      const armSilenceTimer = () => {
        clearSilenceTimer();
        silenceTimer.current = window.setTimeout(() => {
          silenceTimer.current = null;
          if (recognitionRef.current === recognition) {
            setNotice("Stopped listening after five seconds of silence. Your transcript is still in the composer.");
            recognition.stop();
          }
        }, SILENCE_TIMEOUT_MS);
      };
      recognition.onspeechstart = clearSilenceTimer;
      recognition.onspeechend = armSilenceTimer;
      recognition.onresult = event => {
        let interim = "";
        for (let index = event.resultIndex; index < event.results.length; index += 1) {
          const part = event.results[index][0]?.transcript ?? "";
          if (event.results[index].isFinal) finalTranscript.current += part;
          else interim += part;
        }
        const dictated = finalTranscript.current + interim;
        if (dictated.trim()) {
          onTranscript([currentText.trimEnd(), dictated.trimStart()].filter(Boolean).join(" "));
          armSilenceTimer();
        }
      };
      recognition.onerror = event => {
        const messages: Record<string, string> = {
          "not-allowed": "Allow microphone access in your browser to use voice input.",
          "service-not-allowed": "Your browser blocked its speech recognition service. Check microphone and browser permissions, or try Chrome or Edge.",
          "no-speech": "No speech was detected. Try again.",
          network: "The browser could not reach its speech recognition service. Check your connection or try Chrome or Edge.",
        };
        setError(messages[event.error ?? ""] ?? "Voice input stopped. Try again.");
      };
      recognition.onend = () => {
        clearSilenceTimer();
        recognitionRef.current = null;
        setListening(false);
        setPreparing(false);
      };
      recognitionRef.current = recognition;
      const start = (localLanguage?: string) => {
        if (localLanguage) {
          recognition.lang = localLanguage;
          recognition.processLocally = true;
        }
        recognition.start();
        setPreparing(false);
        setListening(true);
        armSilenceTimer();
      };

      if (localSupport?.availability === "available") {
        // Start synchronously in the click handler so browser user activation is preserved.
        start(localSupport.language);
      } else if (localSupport?.availability === "downloadable" && Recognition.install) {
        // Language-pack installs require a user gesture. After install, ask for another click
        // so recognition.start() also runs with fresh user activation.
        setPreparing(true);
        let installation: Promise<boolean>;
        try {
          installation = Recognition.install({ langs: [localSupport.language] });
        } catch (failure) {
          recognitionRef.current = null;
          setPreparing(false);
          setLocalSupport({ ...localSupport, availability: "unavailable" });
          const reason = failure instanceof DOMException && failure.name === "NotAllowedError"
            ? "The browser blocked the local language-pack install."
            : "The local language-pack install failed.";
          setError(`${reason} Tap Speak again to try your browser’s online recognition service.`);
          return;
        }
        void installation!.then(installed => {
          recognitionRef.current = null;
          setPreparing(false);
          if (installed) {
            setLocalSupport({ ...localSupport, availability: "available" });
            setError(`On-device recognition is ready for ${localSupport.language}. Tap Speak again to start.`);
          } else {
            setLocalSupport({ ...localSupport, availability: "unavailable" });
            setError("The local language pack could not be installed. Tap Speak again to try your browser’s online recognition service.");
          }
        }).catch(failure => {
          recognitionRef.current = null;
          setPreparing(false);
          setLocalSupport({ ...localSupport, availability: "unavailable" });
          const reason = failure instanceof DOMException && failure.name === "NotAllowedError"
            ? "The browser blocked the local language-pack install."
            : "The local language-pack install failed.";
          setError(`${reason} Tap Speak again to try your browser’s online recognition service.`);
        });
      } else {
        // SpeechRecognition still works in browsers without on-device packs. In that case
        // the browser chooses its recognition service; it may require an internet connection.
        start();
      }
    } catch {
      recognitionRef.current = null;
      setListening(false);
      setError("Voice input could not start. Check your browser’s microphone settings.");
    }
  }, [Recognition, disabled, localSupport, onTranscript]);

  useEffect(() => {
    if (disabled) stopListening();
  }, [disabled, stopListening]);

  useEffect(() => () => {
    if (recognitionRef.current) {
      if (silenceTimer.current !== null) window.clearTimeout(silenceTimer.current);
      silenceTimer.current = null;
      recognitionRef.current.onspeechstart = null;
      recognitionRef.current.onspeechend = null;
      recognitionRef.current.onend = null;
      recognitionRef.current.onerror = null;
      recognitionRef.current.onresult = null;
      recognitionRef.current.abort();
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
  }, []);

  const speak = useCallback((text: string) => {
    if (!canSpeak || !readingReplies || !text.trim()) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text.slice(0, 5000));
    utterance.lang = navigator.language || "en-US";
    window.speechSynthesis.speak(utterance);
  }, [canSpeak, readingReplies]);

  const toggleReading = useCallback(() => {
    setReadingReplies(value => {
      if (value && canSpeak) window.speechSynthesis.cancel();
      return !value;
    });
  }, [canSpeak]);

  return {
    canListen, canSpeak, listening, preparing, readingReplies, error, notice,
    localRecognition: localSupport?.availability === "available",
    startListening, stopListening, speak,
    toggleReading,
    clearError: () => { setError(""); setNotice(""); },
  };
}
