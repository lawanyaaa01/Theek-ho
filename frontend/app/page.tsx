"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Auto } from "@/components/art/auto";
import { Capsule } from "@/components/art/capsule";
import { Door } from "@/components/art/door";
import { FoodArt, Steam } from "@/components/art/food-art";
import { ThaliPlate, THALI_SPOTS } from "@/components/art/thali";
import { Toran } from "@/components/art/toran";
import { ButtonLink, ErrorNote, Wide } from "@/components/ui/basics";
import { Icon } from "@/components/ui/icons";
import { Logo } from "@/components/shell";
import { messageOf } from "@/lib/api";
import { homeFor, useSession } from "@/lib/session";
import { site } from "@/lib/site";

const WELCOME_THALI = ["roti", "dal", "palak", "dahi", "chole", "rice", "paneer"];

function WelcomeThali() {
  return (
    <div className="relative mx-auto w-full max-w-[460px]">
      <ThaliPlate className="w-full" />
      {WELCOME_THALI.map((food, index) => {
        const spot = THALI_SPOTS[index]!;
        return (
          <div
            key={food}
            className="absolute -translate-x-1/2 -translate-y-1/2"
            style={{ left: `${spot.left}%`, top: `${spot.top}%`, width: `${spot.size}%` }}
          >
            <Steam food={food} />
            <FoodArt food={food} className="w-full" />
          </div>
        );
      })}
      <Capsule
        color="#d61f5c"
        className="animate-bob absolute -left-2 top-2 w-24 [--tilt:-18deg] sm:-left-10 sm:w-32"
      />
      <Capsule
        color="#5a2a9c"
        className="animate-bob absolute -right-2 bottom-4 w-24 [--tilt:14deg] [animation-delay:-1.2s] sm:-right-8 sm:w-32"
      />
    </div>
  );
}

type DemoRole = "patient" | "staff" | "doctor" | "pharmacist";

export default function WelcomePage() {
  const { user, startSession } = useSession();
  const router = useRouter();
  const [opening, setOpening] = useState<DemoRole | null>(null);
  const [problem, setProblem] = useState("");

  async function openDemo(role: DemoRole) {
    setOpening(role);
    setProblem("");
    try {
      const demoUser = await startSession("/auth/demo", { role });
      router.push(homeFor(demoUser.role));
    } catch (error) {
      setProblem(messageOf(error));
      setOpening(null);
    }
  }

  return (
    <main className="overflow-hidden bg-marigold">
      <Toran />
      <Wide className="flex items-center justify-between pt-2">
        <Logo />
        {user ? (
          <ButtonLink href={homeFor(user.role)}>Open my page</ButtonLink>
        ) : (
          <ButtonLink href="/sign-in">Sign in</ButtonLink>
        )}
      </Wide>

      <Wide className="grid grid-cols-1 items-center gap-10 pb-36 pt-10 lg:grid-cols-[1.05fr_1fr] lg:pt-14">
        <div>
          <h1 className="text-6xl sm:text-7xl lg:text-8xl">Home from hospital. Now what?</h1>
          <p className="mt-5 max-w-lg text-2xl">
            {site.name} turns prescriptions from every hospital into one simple day: which tablet
            now, what you can eat, where to buy it, and when to go back.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <ButtonLink href="#doors" className="min-h-14 px-7 text-xl">
              Try the demo
            </ButtonLink>
            <ButtonLink href="/sign-in?new=1" color="white" className="min-h-14 px-7 text-xl">
              Make an account
            </ButtonLink>
          </div>
        </div>
        <WelcomeThali />
      </Wide>

      <div aria-hidden className="relative h-0">
        <div className="absolute inset-x-0 bottom-0 h-3 bg-ink" />
        <div className="animate-drift absolute -left-44 bottom-1 w-36 [animation-duration:16s]">
          <Auto className="w-full" />
        </div>
      </div>

      <section id="doors" className="bg-hibiscus py-16 text-white">
        <Wide>
          <h2 className="text-5xl sm:text-6xl">Which door is yours?</h2>
          <p className="mt-2 text-xl">Each opens a demo with made-up people. No sign-up needed.</p>
          {problem && (
            <div className="mt-5">
              <ErrorNote message={problem} />
            </div>
          )}
          <div className="mt-10 grid grid-cols-2 gap-5 sm:gap-10 lg:grid-cols-4 lg:gap-8">
            <Door
              title="Patient"
              text="See today's tablets, build a thali, check side effects."
              frameColor="#ffb91d"
              leafColor="#0c7c45"
              panelColor="#35b56a"
              isBusy={opening === "patient"}
              onOpen={() => openDemo("patient")}
            >
              <span className="grid size-full place-items-center bg-sky p-6">
                <span className="relative w-4/5">
                  <ThaliPlate className="w-full" />
                  <span className="absolute inset-[18%]">
                    <FoodArt food="dal" className="size-full" />
                  </span>
                </span>
              </span>
            </Door>
            <Door
              title="Hospital staff"
              text="Photograph a prescription. We check it against every other hospital."
              frameColor="#ffb91d"
              leafColor="#046a72"
              panelColor="#2aa5a0"
              isBusy={opening === "staff"}
              onOpen={() => openDemo("staff")}
            >
              <span className="grid size-full place-items-center bg-tangerine text-ink">
                <Icon name="file" className="size-3/5" />
              </span>
            </Door>
            <Door
              title="Doctor"
              text="See who needs attention and read a one-page summary."
              frameColor="#ffb91d"
              leafColor="#5a2a9c"
              panelColor="#8a55d1"
              isBusy={opening === "doctor"}
              onOpen={() => openDemo("doctor")}
            >
              <span className="grid size-full place-items-center bg-teal-light p-6">
                <Capsule color="#d61f5c" className="animate-bob w-4/5 [--tilt:-10deg]" />
              </span>
            </Door>
            <Door
              title="Pharmacy"
              text="Share your shelf, and answer patients who need a medicine."
              frameColor="#ffb91d"
              leafColor="#ff7a2f"
              panelColor="#ffa36b"
              isBusy={opening === "pharmacist"}
              onOpen={() => openDemo("pharmacist")}
            >
              <span className="grid size-full place-items-center bg-leaf-light text-leaf">
                <Icon name="shop" className="size-3/5" />
              </span>
            </Door>
          </div>
        </Wide>
      </section>

      <footer className="bg-ink py-10 text-white">
        <Wide className="flex flex-wrap items-center justify-between gap-4">
          <p className="max-w-2xl">
            {site.name} helps you follow what your doctor wrote. It does not give medical advice. In
            an emergency call {site.emergencyNumber}.
          </p>
          <Link href="/sign-in" className="font-bold underline underline-offset-4">
            Sign in
          </Link>
        </Wide>
      </footer>
    </main>
  );
}
