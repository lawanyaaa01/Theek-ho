"use client";

import { ProfileForm } from "@/components/profile-form";
import { TextSizeChoice } from "@/components/text-size";
import { ErrorNote, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { messageOf } from "@/lib/api";
import type { Profile } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export default function SettingsPage() {
  const { data: profile, error, mutate } = useApi<Profile>("/patients/me/profile");
  return (
    <Room color="bg-jamun-light">
      <Wide>
        <PageTitle title="Settings" text="Tell the app about your day, and it fits around you." />
        <div className="mb-6 rounded-[2rem] bg-sky p-6">
          <TextSizeChoice />
        </div>
        {error && <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />}
        {!profile && !error && <Loading />}
        {profile && <ProfileForm patientId="me" profile={profile} onSaved={mutate} />}
      </Wide>
    </Room>
  );
}
