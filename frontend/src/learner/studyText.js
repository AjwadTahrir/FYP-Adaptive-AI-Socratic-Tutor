// Study wording shown to participants. Replace the [bracketed] parts with the
// approved text from the ethics application before the study.

export const STUDY_TITLE = "Learning regular expressions with an AI tutor";

export const INFO_SHEET = [
  {
    heading: "What is this study about?",
    body: "This study looks at how an AI tutor can help university students learn regular expressions. You will take a short test, read a short lesson (about 5 minutes), work with the tutor for about 25 minutes, take another short test and answer a questionnaire. Seven days later you will be asked to take one more short test (about 10 minutes).",
  },
  {
    heading: "What data is collected?",
    body: "Your answers to the tests and questionnaire, your messages and patterns in the tutoring session, and timing information (for example, how long you take to reply). You will not be asked for your name or email. You get a random participant code instead; please write it down, because you need it for the second test.",
  },
  {
    heading: "The webcam is optional",
    body: "If you allow it, the webcam is used only inside your browser to estimate, every 10 seconds, how likely it is that you look confused or distracted, and how much of the time your face was in view. Only these numbers are sent to the study; no video or images ever leave your computer. You can turn the webcam off at any time with one click. Saying no to the webcam does not affect anything else in the study.",
  },
  {
    heading: "The AI tutor",
    body: "Your messages to the tutor are sent to an AI language model provider to write the tutor's replies. Do not type personal information (such as your name) into the chat. Your participant code and webcam data are never sent to the AI provider.",
  },
  {
    heading: "Taking part is voluntary",
    body: "You can stop at any time without giving a reason. You can also withdraw your data later using your participant code and the 'Withdraw' link; all your data is then deleted. Your data is pseudonymous (linked to your code, not your name) and is used only for this research.",
  },
  {
    heading: "Contact",
    body: "[Researcher name, faculty and contact email]. [Supervisor name and contact]. [Ethics approval reference].",
  },
];

export const CONSENT_STATEMENTS = [
  "I have read the information above and had the chance to ask questions.",
  "I understand that taking part is voluntary and that I can withdraw at any time.",
  "I agree that my pseudonymous data (linked to my participant code, not my name) may be used in the final year project report.",
];

export const PRIOR_EXPERIENCE = [
  { value: "none", label: "None: I have not used regular expressions" },
  { value: "a little", label: "A little: I have seen or copied a few" },
  { value: "some", label: "Some: I have written simple ones myself" },
  { value: "a lot", label: "A lot: I use them regularly" },
];

export const LEARNING_PREFERENCE = [
  { value: "worked examples", label: "Seeing worked examples" },
  { value: "trying things myself", label: "Trying things myself" },
  { value: "being asked questions", label: "Being asked questions that make me think" },
  { value: "short explanations", label: "Short explanations, then practice" },
];
