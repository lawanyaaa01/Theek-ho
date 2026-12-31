"use client";

/** Who is signed in. The access token stays in memory; the refresh cookie is httpOnly. */

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useSWRConfig } from "swr";
import { api, refreshSession, setAccessToken } from "./api";
import type { Role, Session, User } from "./types";

type State =
  | { status: "loading"; user: null }
  | { status: "signed_out"; user: null }
  | { status: "unreachable"; user: null }
  | { status: "signed_in"; user: User };

interface SessionActions {
  startSession: (path: string, body: unknown) => Promise<User>;
  signOut: () => Promise<void>;
}

const SessionContext = createContext<(State & SessionActions) | null>(null);

export function homeFor(role: Role): string {
  if (role === "patient") return "/today";
  if (role === "pharmacist") return "/pharmacy-desk";
  return role === "admin" ? "/admin" : "/care";
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<State>({ status: "loading", user: null });
  const { mutate } = useSWRConfig();

  useEffect(() => {
    refreshSession()
      .then((session) =>
        setState(
          session
            ? { status: "signed_in", user: session.user }
            : { status: "signed_out", user: null },
        ),
      )
      .catch(() => setState({ status: "unreachable", user: null }));
  }, []);

  const forgetData = useCallback(
    () => mutate(() => true, undefined, { revalidate: false }),
    [mutate],
  );

  const startSession = useCallback(
    async (path: string, body: unknown) => {
      const session = await api.post<Session>(path, body);
      await forgetData();
      setAccessToken(session.access_token);
      setState({ status: "signed_in", user: session.user });
      return session.user;
    },
    [forgetData],
  );

  const signOut = useCallback(async () => {
    await api.post("/auth/logout").catch(() => undefined);
    setAccessToken(null);
    setState({ status: "signed_out", user: null });
    await forgetData();
  }, [forgetData]);

  const value = useMemo(
    () => ({ ...state, startSession, signOut }),
    [state, startSession, signOut],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession must be used inside SessionProvider");
  return session;
}
