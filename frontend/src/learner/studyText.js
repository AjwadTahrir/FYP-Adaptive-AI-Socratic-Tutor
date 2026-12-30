// Study wording shown to participants. Replace the [bracketed] parts with the
// approved text from the ethics application before the study.

export const STUDY_TITLE = "Learn regular expressions by writing them";

export const INFO_SHEET = [
  {
    heading: "What is this study about?",
    body: "This study looks at how an AI tutor can help university students learn regular expressions. In one session of about 75 minutes you will read four short lessons, take a short test, practise four skills with the tutor, take another short test and answer a questionnaire. Seven days later you will be asked to take one more short test (about 15 minutes).",
  },
  {
    heading: "What data is collected?",
    body: "Your answers to the tests and questionnaire, your messages and patterns in the tutoring session, and timing information (for example, how long you take to reply). You will not be asked for your name or email. You get a random participant code instead; please write it down, because you need it for the second test.",
  },
  {
    heading: "The AI tutor",
    body: "The study compares two versions of the tutor. You will use both, on different skills, and you will not be told which one you are using until the study is over. Your messages to the tutor are sent to an AI language model provider to write the tutor's replies. Do not type personal information (such as your name) into the chat. Your participant code is never sent to the AI provider. When a pattern does not work, the system also makes an automatic guess at the reason. That guess can be wrong. It is used for research and never to judge you.",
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
  "I understand that the tutor uses an AI language model and that its automatic judgements can be wrong.",
  "I agree that my pseudonymous data (linked to my participant code, not my name) may be used in the final year project report.",
];

export const PRIOR_EXPERIENCE = [
  { value: "none", label: "None: I have not used regular expressions" },
  { value: "a little", label: "A little: I have seen or copied a few" },
  { value: "some", label: "Some: I have written simple ones myself" },
  { value: "a lot", label: "A lot: I use them regularly" },
];

// Shown to people who join with a class code. This use is not part of the study.
export const INFO_CLASS = [
  {
    heading: "What this is",
    body: "Klass teaches regular expressions through short lessons and problems, with an AI tutor beside you. You can use it at your own pace.",
  },
  {
    heading: "What is stored",
    body: "Your patterns, your messages and your progress, linked to a random code. Your name and email are not asked for. Your lecturer sees totals for the class when at least five people have practised a skill, and never your own work.",
  },
  {
    heading: "The AI tutor",
    body: "Your messages are sent to an AI language model provider to write the replies. Do not type personal information into them. The system also makes automatic judgements about your patterns, and these can be wrong.",
  },
  {
    heading: "Leaving",
    body: "You can stop whenever you like. With your code you can delete everything that is linked to it.",
  },
];

export const CLASS_STATEMENTS = ["I have read this and want to use Klass."];

export const LEARNING_PREFERENCE = [
  { value: "worked examples", label: "Seeing worked examples" },
  { value: "trying things myself", label: "Trying things myself" },
  { value: "being asked questions", label: "Being asked questions that make me think" },
  { value: "short explanations", label: "Short explanations, then practice" },
];
