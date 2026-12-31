import { HomeChecksView } from "@/components/home-checks";
import { PageTitle, Room, Wide } from "@/components/ui/basics";

export default function TrackPage() {
  return (
    <Room color="bg-sky-light">
      <Wide>
        <PageTitle title="Track" text="Blood pressure, sugar and your wound, in one place." />
        <HomeChecksView patientId="me" canPlan />
      </Wide>
    </Room>
  );
}
