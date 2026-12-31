import type { ReactNode } from "react";
import { Shell } from "@/components/shell";

export default function PatientLayout({ children }: { children: ReactNode }) {
  return <Shell allow={["patient"]}>{children}</Shell>;
}
