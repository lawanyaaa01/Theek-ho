"use client";

import { useState } from "react";
import { Button, ErrorNote, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { api, messageOf } from "@/lib/api";
import { roleNames, timeAgo } from "@/lib/format";
import type { WaitingAccount } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export default function AdminPage() {
  const { data: accounts, error, mutate } = useApi<WaitingAccount[]>("/admin/accounts");
  const [problem, setProblem] = useState("");

  async function decide(action: Promise<unknown>) {
    setProblem("");
    try {
      await action;
      await mutate();
    } catch (failure) {
      setProblem(messageOf(failure));
    }
  }

  return (
    <Room color="bg-jamun-light">
      <Wide>
        <PageTitle
          title="New accounts"
          text="Look up the number with the medical council, pharmacy council or hospital before you approve."
        />
        {(error || problem) && <ErrorNote message={problem || messageOf(error)} />}
        {!accounts && !error && <Loading />}
        {accounts?.length === 0 && (
          <p className="rounded-[2rem] bg-white p-6 text-xl">Nobody is waiting.</p>
        )}
        <ul className="space-y-4">
          {accounts?.map((account) => (
            <li
              key={account.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-[2rem] bg-white p-6"
            >
              <div>
                <h2 className="text-3xl">{account.full_name}</h2>
                <p>
                  <b>{roleNames[account.role]}</b> at {account.workplace}
                </p>
                <p>
                  Number: <b>{account.licence_number}</b>. {account.email}, asked{" "}
                  {timeAgo(account.created_at)}
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  color="leaf"
                  onClick={() => decide(api.post(`/admin/accounts/${account.id}/approve`))}
                >
                  Approve
                </Button>
                <Button
                  color="quiet"
                  onClick={() => decide(api.delete(`/admin/accounts/${account.id}`))}
                >
                  Turn away and delete
                </Button>
              </div>
            </li>
          ))}
        </ul>
      </Wide>
    </Room>
  );
}
