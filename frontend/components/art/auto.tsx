/** A Mumbai auto-rickshaw. Its wheels turn while it drives. */

function Wheel({ x }: { x: number }) {
  return (
    <g transform={`translate(${x} 88)`}>
      <circle r="13" fill="#2a1033" />
      <g className="animate-spin-slow" style={{ animationDuration: "1.2s" }}>
        <circle r="6.500" fill="#dfe5ea" />
        <path d="M-6 0H6M0-6V6" stroke="#8b98a5" strokeWidth="2" />
      </g>
    </g>
  );
}

interface AutoProps {
  className?: string;
  width?: number;
  height?: number;
}

export function Auto(props: AutoProps) {
  return (
    <svg viewBox="0 0 150 104" fill="none" aria-hidden {...props}>
      <path d="M22 84V40Q22 12 54 10H92Q110 12 120 44L128 60Q136 66 136 84Z" fill="#2a1033" />
      <path d="M22 40Q24 12 54 10H92Q108 12 116 36L22 42Z" fill="#ffb91d" />
      <path d="M22 62H132Q136 68 136 84H22Z" fill="#ffb91d" />
      <path d="M36 44H66V62H36Z" fill="#6b4a78" />
      <path d="M76 44H108L116 62H76Z" fill="#d9f3ff" />
      <path d="M84 47l-5 12M94 47l-5 12" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
      <circle cx="52" cy="50" r="8" fill="#c98a5b" />
      <path d="M44 48a8 8 0 0 1 16 0Z" fill="#f1f1f1" />
      <path d="M41 62q0-7 11-7t11 7Z" fill="#d61f5c" />
      <circle cx="131" cy="71" r="5" fill="#fff6cf" stroke="#c95000" strokeWidth="1.500" />
      <path d="M22 72H134" stroke="#0c7c45" strokeWidth="5" />
      <Wheel x={44} />
      <Wheel x={114} />
    </svg>
  );
}
