"use client";

/** A picture that needs a signed-in request. It is held in memory and never gets a public link. */

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export function usePrivateFile(path: string | null) {
  const [file, setFile] = useState<{ url: string; isPdf: boolean }>();
  useEffect(() => {
    if (!path) return;
    let url = "";
    let isGone = false;
    api
      .file(path)
      .then((blob) => {
        if (isGone) return;
        url = URL.createObjectURL(blob);
        setFile({ url, isPdf: blob.type === "application/pdf" });
      })
      .catch(() => undefined);
    return () => {
      isGone = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [path]);
  return file;
}

export function PrivateImage({
  path,
  alt,
  className,
}: {
  path: string;
  alt: string;
  className: string;
}) {
  const file = usePrivateFile(path);
  if (!file) return <span className={`block bg-ink/10 ${className}`} />;
  // eslint-disable-next-line @next/next/no-img-element -- a private file held in memory
  return <img src={file.url} alt={alt} className={className} />;
}
