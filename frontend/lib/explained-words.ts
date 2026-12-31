import type { FoodTiming } from "./types";

/** Fixed, hand-written words for the "explained" page. No AI writes medical text here. */

export type Language = "en" | "hi" | "mr";

export const languageNames: Record<Language, string> = {
  en: "English",
  hi: "हिन्दी",
  mr: "मराठी",
};

interface Words {
  why: string;
  paperSays: string;
  itMeans: string;
  morning: string;
  noon: string;
  night: string;
  tablets: (count: number) => string;
  none: string;
  whenNeeded: string;
  timing: Record<FoodTiming, string>;
  quizTitle: string;
  quiz: (medicine: string) => string;
  right: string;
  wrong: string;
}

export const words: Record<Language, Words> = {
  en: {
    why: "Why you were in hospital",
    paperSays: "Your paper says",
    itMeans: "It means",
    morning: "Morning",
    noon: "Afternoon",
    night: "Night",
    tablets: (count) => (count === 1 ? "1 tablet" : `${count} tablets`),
    none: "None",
    whenNeeded: "Take this only when you need it, as your doctor told you.",
    timing: {
      any_time: "",
      before_food: "Take it 30 minutes before food.",
      with_food: "Take it with food.",
      after_food: "Take it 30 minutes after food.",
    },
    quizTitle: "Did you understand?",
    quiz: (medicine) => `How many ${medicine} tablets at night?`,
    right: "Yes, that is right.",
    wrong: "Not quite. Look at the moon above and try again.",
  },
  hi: {
    why: "आप अस्पताल में क्यों थे",
    paperSays: "आपके कागज़ पर लिखा है",
    itMeans: "इसका मतलब",
    morning: "सुबह",
    noon: "दोपहर",
    night: "रात",
    tablets: (count) => (count === 1 ? "1 गोली" : `${count} गोलियाँ`),
    none: "नहीं लेनी",
    whenNeeded: "यह सिर्फ़ ज़रूरत होने पर लें, जैसा डॉक्टर ने बताया है।",
    timing: {
      any_time: "",
      before_food: "इसे खाने से 30 मिनट पहले लें।",
      with_food: "इसे खाने के साथ लें।",
      after_food: "इसे खाने के 30 मिनट बाद लें।",
    },
    quizTitle: "समझ में आया?",
    quiz: (medicine) => `रात को ${medicine} की कितनी गोलियाँ लेनी हैं?`,
    right: "हाँ, बिल्कुल सही।",
    wrong: "ऊपर चाँद को देखकर फिर से चुनिए।",
  },
  mr: {
    why: "तुम्ही रुग्णालयात का होतात",
    paperSays: "तुमच्या कागदावर लिहिले आहे",
    itMeans: "याचा अर्थ",
    morning: "सकाळी",
    noon: "दुपारी",
    night: "रात्री",
    tablets: (count) => (count === 1 ? "1 गोळी" : `${count} गोळ्या`),
    none: "घ्यायची नाही",
    whenNeeded: "डॉक्टरांनी सांगितल्याप्रमाणे फक्त गरज असेल तेव्हाच घ्या.",
    timing: {
      any_time: "",
      before_food: "जेवणाच्या 30 मिनिटे आधी घ्या.",
      with_food: "जेवणासोबत घ्या.",
      after_food: "जेवणानंतर 30 मिनिटांनी घ्या.",
    },
    quizTitle: "समजले का?",
    quiz: (medicine) => `रात्री ${medicine} च्या किती गोळ्या घ्यायच्या?`,
    right: "हो, अगदी बरोबर.",
    wrong: "वरचा चंद्र पाहून पुन्हा निवडा.",
  },
};
