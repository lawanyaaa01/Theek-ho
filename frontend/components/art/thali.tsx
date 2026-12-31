/** A steel thali. The shine moves slowly, as if someone just set it down in the light. */

export function ThaliPlate({ className = "" }: { className?: string }) {
  return (
    <div aria-hidden className={`relative aspect-square ${className}`}>
      <div className="absolute inset-[1%] translate-y-[3%] rounded-full bg-ink/25" />
      <svg viewBox="0 0 400 400" className="absolute inset-0 size-full" fill="none">
        <circle cx="200" cy="200" r="198" fill="#7f8d9a" />
        <circle cx="200" cy="200" r="194" fill="#f5f8fa" />
        <circle cx="200" cy="200" r="178" fill="#b4c0ca" />
        <circle cx="200" cy="203" r="174" fill="#dbe3e9" />
        <circle cx="200" cy="203" r="140" stroke="#c6d0d8" strokeWidth="2" />
        <circle cx="200" cy="203" r="98" stroke="#c6d0d8" strokeWidth="2" />
      </svg>
      <div
        className="animate-spin-slow absolute inset-[4%] rounded-full opacity-70"
        style={{
          background:
            "conic-gradient(from 0deg, transparent 0 8%, #fff 13%, transparent 19% 50%, transparent 55%, #fff 62%, transparent 68% 100%)",
        }}
      />
    </div>
  );
}

/** Where each food sits: two breads or rice in the middle, bowls around them. */
export const THALI_SPOTS = [
  { left: 50, top: 50, size: 30 },
  { left: 50, top: 17, size: 24 },
  { left: 80, top: 34, size: 24 },
  { left: 80, top: 67, size: 24 },
  { left: 50, top: 84, size: 24 },
  { left: 20, top: 67, size: 24 },
  { left: 20, top: 34, size: 24 },
];
