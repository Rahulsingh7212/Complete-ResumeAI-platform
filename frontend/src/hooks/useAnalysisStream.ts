// src/hooks/useAnalysisStream.ts

import { useState, useCallback, useEffect, useRef } from "react";
import api from "@/lib/axios";
import axios from "axios";
import { SSEEvent } from "@/types";

interface UseAnalysisStreamReturn {
  isAnalyzing: boolean;
  streamedText: string;
  score: number | null;
  sections: Record<string, string>;
  analysisId: string | null;
  remaining: number | null;
  error: string;
  isComplete: boolean;
  analyze: (resumeId: string, jobDescription?: string) => Promise<void>;
  reset: () => void;
}

export function useAnalysisStream(): UseAnalysisStreamReturn {
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [streamedText, setStreamedText] = useState("");
  const [score, setScore] = useState<number | null>(null);
  const [sections, setSections] = useState<Record<string, string>>({});
  const [analysisId, setAnalysisId] = useState<string | null>(null);
  const [remaining, setRemaining] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [isComplete, setIsComplete] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    setIsAnalyzing(false);
    setStreamedText("");
    setScore(null);
    setSections({});
    setAnalysisId(null);
    setRemaining(null);
    setError("");
    setIsComplete(false);
  }, []);

  const analyze = useCallback(async (resumeId: string, jobDescription?: string) => {
    abortRef.current?.abort();
    setIsAnalyzing(true);
    setStreamedText("");
    setScore(null);
    setSections({});
    setAnalysisId(null);
    setRemaining(null);
    setError("");
    setIsComplete(false);

    const abortController = new AbortController();
    abortRef.current = abortController;

    try {
      const response = await api.post<ReadableStream<Uint8Array>>(
        `/analysis/analyze/${resumeId}`,
        { job_description: jobDescription || null },
        { adapter: "fetch", responseType: "stream", signal: abortController.signal },
      );
      const reader = response.data.getReader();
      let receivedResult = false;
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith("data: ")) continue;

          const data = trimmed.slice(6).trim();
          if (data === "[DONE]") break;

          try {
            const event: SSEEvent = JSON.parse(data);

            switch (event.type) {
              case "chunk":
                if (event.content) {
                  setStreamedText((prev) => prev + event.content);
                }
                break;
              case "score":
                if (event.score !== undefined) {
                  setScore(event.score);
                }
                break;
              case "complete":
                if (event.sections) setSections(event.sections);
                if (event.analysis_id) setAnalysisId(event.analysis_id);
                if (event.remaining !== undefined) setRemaining(event.remaining);
                receivedResult = true;
                setIsComplete(true);
                break;
              case "error":
                receivedResult = true;
                setError(event.message || "Analysis failed");
                break;
            }
          } catch {
            // Ignore malformed JSON
          }
        }
      }
      if (!receivedResult) throw new Error("The analysis stream ended early. Please try again.");
    } catch (err: unknown) {
      if (abortController.signal.aborted) return;
      let message = err instanceof Error ? err.message : "Analysis failed. Please try again.";
      if (axios.isAxiosError(err) && err.response?.data instanceof ReadableStream) {
        const body = await new Response(err.response.data).json().catch(() => null);
        if (typeof body?.detail === "string") message = body.detail;
      }
      if (!abortController.signal.aborted) setError(message);
    } finally {
      if (abortRef.current === abortController) setIsAnalyzing(false);
    }
  }, []);

  return {
    isAnalyzing,
    streamedText,
    score,
    sections,
    analysisId,
    remaining,
    error,
    isComplete,
    analyze,
    reset,
  };
}