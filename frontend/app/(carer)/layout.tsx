import type { ReactNode } from "react";
import { Shell } from "@/components/shell";

export default function CarerLayout({ children }: { children: ReactNode }) {
  return <Shell allow={["doctor", "staff", "family"]}>{children}</Shell>;
}
