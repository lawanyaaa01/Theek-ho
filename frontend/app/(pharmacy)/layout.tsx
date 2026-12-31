import type { ReactNode } from "react";
import { Shell } from "@/components/shell";

export default function PharmacyLayout({ children }: { children: ReactNode }) {
  return <Shell allow={["pharmacist"]}>{children}</Shell>;
}
