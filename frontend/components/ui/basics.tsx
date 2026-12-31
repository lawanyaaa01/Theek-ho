import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";
import { site } from "@/lib/site";
import type { Source } from "@/lib/types";

const buttonColors = {
  ink: "bg-ink text-white hover:bg-ink/85",
  white: "bg-white text-ink hover:bg-white/80",
  marigold: "bg-marigold text-ink hover:bg-[#ffc94d]",
  hibiscus: "bg-hibiscus text-white hover:bg-[#b8154b]",
  leaf: "bg-leaf text-white hover:bg-[#096336]",
  quiet: "bg-ink/10 text-ink hover:bg-ink/20",
  plain: "bg-transparent text-current underline underline-offset-4 hover:no-underline",
};

const buttonBase =
  "inline-flex min-h-12 items-center justify-center gap-2 rounded-2xl px-5 py-2 font-body text-lg font-bold leading-tight transition active:scale-95 disabled:cursor-not-allowed disabled:opacity-55";

type ButtonColor = keyof typeof buttonColors;

export function Button({
  color = "ink",
  className = "",
  type = "button",
  ...props
}: ComponentProps<"button"> & { color?: ButtonColor }) {
  return (
    <button
      type={type}
      className={`${buttonBase} ${buttonColors[color]} ${className}`}
      {...props}
    />
  );
}

export function ButtonLink({
  color = "ink",
  className = "",
  ...props
}: ComponentProps<typeof Link> & { color?: ButtonColor }) {
  return <Link className={`${buttonBase} ${buttonColors[color]} ${className}`} {...props} />;
}

export function Field({
  label,
  error,
  ...props
}: ComponentProps<"input"> & { label: string; error?: string }) {
  const errorId = `${props.id}-error`;
  return (
    <div>
      <label htmlFor={props.id} className="mb-1 block font-bold">
        {label}
      </label>
      <input
        className="min-h-13 w-full rounded-2xl border-2 border-ink/50 bg-white px-4 text-lg text-ink placeholder:text-ink-soft"
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        {...props}
      />
      {error && (
        <p id={errorId} className="mt-1 font-bold text-hibiscus">
          {error}
        </p>
      )}
    </div>
  );
}

/** A full-width coloured page. Each part of the app is its own painted room. */
export function Room({
  color,
  children,
  className = "",
}: {
  color: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <main className={`min-h-[calc(100dvh-4.5rem)] pb-32 lg:pb-16 ${color} ${className}`}>
      {children}
    </main>
  );
}

export function Wide({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`mx-auto w-full max-w-6xl px-5 sm:px-8 ${className}`}>{children}</div>;
}

export function PageTitle({ title, text }: { title: string; text?: string }) {
  return (
    <div className="pb-6 pt-8 sm:pt-12">
      <title>{`${title}, ${site.name}`}</title>
      <h1 className="text-5xl sm:text-6xl">{title}</h1>
      {text && <p className="mt-2 max-w-xl text-xl">{text}</p>}
    </div>
  );
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white p-4 font-bold text-hibiscus"
    >
      <span>{message}</span>
      {onRetry && <Button onClick={onRetry}>Try again</Button>}
    </div>
  );
}

export function Loading({ text = "One moment" }: { text?: string }) {
  return (
    <div role="status" className="grid place-items-center gap-3 py-20 text-center">
      <svg
        viewBox="0 0 80 80"
        className="animate-spin-slow size-20 [animation-duration:3s]"
        aria-hidden
      >
        {Array.from({ length: 10 }, (_, index) => (
          <ellipse
            key={index}
            cx="40"
            cy="18"
            rx="9"
            ry="14"
            fill={index % 2 ? "#ff7a2f" : "#ffb91d"}
            transform={`rotate(${index * 36} 40 40)`}
          />
        ))}
        <circle cx="40" cy="40" r="11" fill="#fff3c4" />
      </svg>
      <span className="font-bold">{text}</span>
    </div>
  );
}

export function SourceLink({ source }: { source: Source }) {
  return (
    <a
      href={source.url}
      target="_blank"
      rel="noreferrer"
      className="text-base underline underline-offset-4 hover:no-underline"
    >
      Source: {source.name}
    </a>
  );
}
