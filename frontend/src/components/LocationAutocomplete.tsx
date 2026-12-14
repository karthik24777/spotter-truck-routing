import { useEffect, useRef, useState } from "react";
import { MapPin, Loader2 } from "lucide-react";
import { geocodePlaces } from "../api";
import type { GeocodeResult } from "../types";

interface Props {
  label: string;
  placeholder: string;
  value: string;
  onChange: (value: string, coords?: { lat: number; lon: number }) => void;
  accentColor: string;
}

export function LocationAutocomplete({
  label,
  placeholder,
  value,
  onChange,
  accentColor,
}: Props) {
  const [suggestions, setSuggestions] = useState<GeocodeResult[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const skipNextFetchRef = useRef(true);
  const isUserTypingRef = useRef(false);

  useEffect(() => {
    const handleOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  useEffect(() => {
    if (skipNextFetchRef.current || !isUserTypingRef.current) {
      skipNextFetchRef.current = false;
      return;
    }

    const trimmed = value.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      return;
    }

    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      try {
        const res = await geocodePlaces(trimmed, controller.signal);
        setSuggestions(res);
        setIsOpen(res.length > 0);
      } catch {
        // Ignore aborted lookups
      } finally {
        setLoading(false);
      }
    }, 260);

    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [value]);

  const handleSelect = (item: GeocodeResult) => {
    skipNextFetchRef.current = true;
    isUserTypingRef.current = false;
    onChange(item.label, { lat: item.lat, lon: item.lon });
    setSuggestions([]);
    setIsOpen(false);
  };

  return (
    <div ref={containerRef} className="relative">
      <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-slate-400">
        {label}
      </label>
      <div className="relative flex items-center">
        <MapPin
          className="pointer-events-none absolute left-3 h-4 w-4"
          style={{ color: accentColor }}
        />
        <input
          type="text"
          value={value}
          onChange={(e) => {
            isUserTypingRef.current = true;
            onChange(e.target.value, undefined);
          }}
          onFocus={() => {
            if (suggestions.length > 0) setIsOpen(true);
          }}
          placeholder={placeholder}
          required
          className="w-full rounded-lg border border-slate-700/80 bg-[#07131a] py-2 pl-9 pr-8 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-cyan-400/70 focus:ring-1 focus:ring-cyan-400/40"
        />
        {loading && (
          <Loader2 className="absolute right-2.5 h-4 w-4 animate-spin text-slate-400" />
        )}
      </div>

      {isOpen && suggestions.length > 0 && (
        <ul className="absolute z-40 mt-1 max-h-52 w-full overflow-y-auto rounded-lg border border-slate-700 bg-[#0b1c26] py-1 shadow-2xl">
          {suggestions.map((item) => (
            <li key={`${item.label}-${item.lat}-${item.lon}`}>
              <button
                type="button"
                onClick={() => handleSelect(item)}
                className="flex w-full items-start gap-2 px-3 py-2 text-left text-xs text-slate-200 transition hover:bg-cyan-500/15"
              >
                <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400" />
                <span>{item.label}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
