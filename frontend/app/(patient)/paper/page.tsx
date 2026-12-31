"use client";

import { useRouter } from "next/navigation";
import { PaperDesk } from "@/components/paper-desk";
import { PageTitle, Room, Wide } from "@/components/ui/basics";

export default function PaperPage() {
  const router = useRouter();
  return (
    <Room color="bg-tangerine">
      <Wide>
        <PageTitle
          title="Add a paper"
          text="A prescription or discharge paper. We read it. You check it. Then your days fill in."
        />
        <PaperDesk patientId="me" onSaved={() => router.push("/today")} />
      </Wide>
    </Room>
  );
}
