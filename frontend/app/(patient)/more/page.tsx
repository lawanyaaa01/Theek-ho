"use client";

import Link from "next/link";
import { Button, PageTitle, Room, Wide } from "@/components/ui/basics";
import { MedicineListCredits } from "@/components/medicine-list-credits";
import { Icon, type IconName } from "@/components/ui/icons";
import { useSession } from "@/lib/session";

const pages: { href: string; title: string; text: string; icon: IconName; color: string }[] = [
  {
    href: "/passport",
    title: "Health passport",
    text: "All your hospitals on one page, with an emergency QR card",
    icon: "passport",
    color: "bg-teal text-white",
  },
  {
    href: "/pharmacy",
    title: "Find a pharmacy",
    text: "The nearest one that has your medicines now",
    icon: "shop",
    color: "bg-leaf text-white",
  },
  {
    href: "/safety",
    title: "Side effects",
    text: "What to watch for, and which medicines clash",
    icon: "safety",
    color: "bg-hibiscus text-white",
  },
  {
    href: "/paper",
    title: "Add a paper",
    text: "After a hospital stay or a new prescription",
    icon: "camera",
    color: "bg-tangerine",
  },
  {
    href: "/explained",
    title: "Paper, explained",
    text: "In English, Hindi or Marathi",
    icon: "file",
    color: "bg-marigold",
  },
  {
    href: "/summary",
    title: "Doctor summary",
    text: "One page for your next visit",
    icon: "print",
    color: "bg-sky",
  },
  {
    href: "/share",
    title: "Who can see this",
    text: "Family, doctors and hospitals, and what they opened",
    icon: "people",
    color: "bg-jamun text-white",
  },
  {
    href: "/chart",
    title: "Fridge chart",
    text: "A printed week, for days without a phone",
    icon: "print",
    color: "bg-white",
  },
  {
    href: "/settings",
    title: "Settings",
    text: "Meal times, allergies, diet, home and bigger text",
    icon: "settings",
    color: "bg-white",
  },
];

export default function MorePage() {
  const { user, signOut } = useSession();
  return (
    <Room color="bg-jamun-light">
      <Wide>
        <PageTitle title="More" />
        <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {pages.map((page) => (
            <li key={page.href}>
              <Link
                href={page.href}
                className={`flex min-h-36 items-center gap-4 rounded-[2rem] p-5 sm:gap-5 sm:p-6 transition hover:-rotate-1 hover:scale-[1.02] ${page.color}`}
              >
                <Icon name={page.icon} className="size-12 shrink-0 sm:size-14" />
                <span className="min-w-0">
                  <b className="block font-display text-3xl font-extrabold leading-tight">
                    {page.title}
                  </b>
                  {page.text}
                </span>
              </Link>
            </li>
          ))}
        </ul>
        <div className="mt-8 flex flex-wrap items-center justify-between gap-3">
          <p>
            Signed in as <b>{user?.full_name}</b>
            {user?.is_demo && ", a made-up demo patient"}
          </p>
          <Button onClick={signOut}>Sign out</Button>
        </div>
        <div className="mt-8">
          <MedicineListCredits />
        </div>
      </Wide>
    </Room>
  );
}