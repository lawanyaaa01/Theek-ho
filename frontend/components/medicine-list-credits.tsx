/** The credit line the publishers of the medicine lists ask for. */
export function MedicineListCredits() {
  return (
    <p className="text-base">
      When loaded, medicine names come from the{" "}
      <a className="underline" href="https://www.nrces.in/resources">
        Common Drug Codes for India
      </a>{" "}
      (NRCeS, C-DAC Pune), shortened to name and ingredients, and clashes from{" "}
      <a className="underline" href="https://ddinter2.scbdd.com/">
        DDInter 2.0
      </a>{" "}
      (CC BY-NC-SA 4.0). Neither publisher has checked this app.
    </p>
  );
}