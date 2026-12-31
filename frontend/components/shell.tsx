"use client";

/** The frame around every signed-in page: top bar, navigation and the sign-in guard. */

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";
import { homeFor, useSession } from "@/lib/session";
import { site } from "@/lib/site";
import type { Role } from "@/lib/types";
import { Messages } from "./messages";
import { Button, ErrorNote, Loading, Wide } from "./ui/basics";
import { Icon, type IconName } from "./ui/icons";

const patientTabs: {
  href: string;
  label: string;
  icon: IconName;
  active: string;
}[] = [
  {
    href: "/today",
    label: "Today",
    icon: "today",
    active: "bg-marigold text-ink",
  },
  {
    href: "/medicines",
    label: "Medicines",
    icon: "medicines",
    active: "bg-jamun text-white",
  },
  { href: "/food", label: "Food", icon: "food", active: "bg-leaf text-white" },
  {
    href: "/track",
    label: "Track",
    icon: "heart",
    active: "bg-hibiscus text-white",
  },
  {
    href: "/visits",
    label: "Appointments",
    icon: "visits",
    active: "bg-sky text-ink",
  },
];

export function Logo() {
  return (
    <span className="flex items-center gap-2 font-display text-2xl font-extrabold leading-none sm:text-3xl">
      <svg viewBox="0 0 48 48" className="size-9" aria-hidden>
        <circle cx="24" cy="24" r="21.500" fill="#ffb91d" stroke="#fff" strokeWidth="3" />
        <path d="M11 27a13 11 0 0 0 26 0Z" fill="#d61f5c" />
        <path d="M24 7v14M17 14h14" stroke="#0c7c45" strokeWidth="6" strokeLinecap="round" />
      </svg>
      <span className="max-[359px]:sr-only">{site.name}</span>
    </span>
  );
}

function PatientTabs({ pathname }: { pathname: string }) {
  return (
    <nav
      aria-label="Main"
      className="steady-size no-print fixed inset-x-0 bottom-0 z-40 border-t-2 border-ink bg-white px-1 pb-[env(safe-area-inset-bottom)] lg:static lg:border-0 lg:p-0"
    >
      <ul className="flex lg:gap-1">
        {patientTabs.map((tab) => {
          const isActive = pathname.startsWith(tab.href);
          return (
            <li key={tab.href} className="flex-1 lg:flex-none">
              <Link
                href={tab.href}
                aria-current={isActive ? "page" : undefined}
                className={`my-1 flex min-h-14 flex-col items-center justify-center gap-0.5 whitespace-nowrap rounded-2xl px-0.5 text-[0.7rem] font-bold leading-tight transition lg:min-h-12 lg:flex-row lg:gap-2 lg:px-2.5 lg:text-[1.06rem] xl:px-4 xl:text-lg ${
                  isActive ? tab.active : "hover:bg-ink/8"
                }`}
              >
                <Icon name={tab.icon} />
                {tab.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/** Doctors, staff and pharmacists see patient data, so an admin checks who they are first. */
function WaitingForApproval({ name, onSignOut }: { name: string; onSignOut: () => void }) {
  return (
    <main className="grid min-h-dvh place-items-center bg-sky p-6">
      <section className="max-w-xl rounded-[2rem] bg-white p-8 text-center">
        <h1 className="text-5xl">Thank you, {name}</h1>
        <p className="mt-3 text-xl">
          We are checking your registration. Patients trust this app with private things, so a
          person looks at each doctor, staff and pharmacy account first.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <Button onClick={() => window.location.reload()}>Check again</Button>
          <Button color="plain" onClick={onSignOut}>
            Sign out
          </Button>
        </div>
      </section>
    </main>
  );
}

export function Shell({ allow, children }: { allow: Role[]; children: ReactNode }) {
  const { status, user, signOut } = useSession();
  const router = useRouter();
  const pathname = usePathname();
  const isAllowed = user !== null && allow.includes(user.role);

  useEffect(() => {
    if (status === "signed_out") router.replace("/");
    if (user && !isAllowed) router.replace(homeFor(user.role));
  }, [status, user, isAllowed, router]);

  // Next.js leaves the scroll position alone when a page starts with a sticky bar.
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  if (status === "unreachable") {
    return (
      <Wide className="py-16">
        <ErrorNote
          message="We could not reach the server. You are still signed in."
          onRetry={() => window.location.reload()}
        />
      </Wide>
    );
  }
  if (!isAllowed) return <Loading text="Opening your home page" />;
  if (!user.is_approved) return <WaitingForApproval name={user.full_name} onSignOut={signOut} />;
  const isPatient = user.role === "patient";

  return (
    <>
      <header className="no-print sticky top-0 z-40 border-b-2 border-ink bg-white">
        <div className="mx-auto flex h-[4.5rem] max-w-7xl items-center justify-between gap-3 px-4 sm:px-8">
          <Link href={homeFor(user.role)} aria-label={`${site.name} home`} className="steady-size">
            <Logo />
          </Link>
          {isPatient && <PatientTabs pathname={pathname} />}
          <div className="flex items-center gap-1">
            <Messages />
            {isPatient ? (
              <>
                <Link
                  href="/more"
                  aria-label="More"
                  className="steady-size grid size-12 place-items-center rounded-2xl hover:bg-ink/8"
                >
                  <Icon name="menu" className="size-7" />
                </Link>
                <Link
                  href="/help"
                  className="steady-size flex min-h-12 items-center gap-2 rounded-2xl bg-hibiscus px-4 font-bold text-white"
                >
                  <Icon name="phone" className="size-5" />
                  Help
                </Link>
              </>
            ) : (
              <Button color="white" onClick={signOut}>
                Sign out
              </Button>
            )}
          </div>
        </div>
      </header>
      {children}
    </>
  );
}
