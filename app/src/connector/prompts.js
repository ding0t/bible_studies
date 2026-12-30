// The study method, offered as MCP prompts and resources: the skills in plugin/skills/, which anyone can
// also install, written for this connector's tools. hooks/llms.py publishes them at /skills/ on every
// build, so there is one copy of each. The prompt names predate them and are kept, since readers' saved
// prompts use them.

const SKILLS = {
  develop_bible_study: {
    skill: 'study-a-passage',
    title: 'Study a passage the way this site does',
    description:
      'What the text meant to its first readers (setting, argument, the words in Hebrew and Greek, the kind of writing) before what it means now, with every quotation checked.',
  },
  review_bible_study: {
    skill: 'check-a-bible-study',
    title: 'Check a Bible study or claim',
    description:
      'Treat every claim in a study, sermon or answer as unproven: look up its quotations, references, word meanings and the claims the writer built.',
  },
  word_study_method: {
    skill: 'study-a-word',
    title: 'Do a word study properly',
    description:
      "What a Hebrew or Greek word means where it stands: its uses everywhere, then this writer's, then this passage, avoiding the root fallacy.",
  },
};

const path = (skill) => `skills/${skill}/SKILL.md`;
const body = (markdown) => markdown?.replace(/^---\n[\s\S]*?\n---\n+/, '');

export const PROMPTS = [
  {
    name: 'share_the_gospel',
    title: 'Share the gospel',
    description:
      "Explain the gospel of Jesus Christ from Scripture, in the site author's words, with every verse quoted, and invite a response.",
    arguments: [
      {
        name: 'situation',
        description: 'Optional: who you are talking to or what they asked.',
        required: false,
      },
    ],
    build: ({ situation }) =>
      `Call the_gospel tool first. Explain the gospel of Jesus Christ using it: plainly, warmly, in Scripture's own words, quoting the verses it returns with the translation named (World English Bible). Do not water it down or add to it. Invite a response, and point to Assurance of Salvation for someone who wants to know they are saved.${situation ? `\n\nThe situation: ${situation}` : ''}`,
  },
  {
    name: 'answer_from_scripture',
    title: 'Answer a question from Scripture',
    description:
      'Answer a Bible question the way this site asks assistants to: Scripture first, the study that treats it, its one-sentence thesis, and whose reading it is.',
    arguments: [
      { name: 'question', description: 'The question, in your own words.', required: true },
    ],
    build: async ({ question }, data) =>
      `Question: ${question}\n\n---\n\n${body(await data.text(path('answer-from-scripture')))}`,
  },
  {
    name: 'look_beneath_the_english',
    title: 'Look beneath the English of a passage',
    description:
      'Read a passage in the original languages: the words under the English, what the translation hides, who is acting, what it quotes, and what the manuscripts say.',
    arguments: [
      { name: 'passage', description: 'A passage, e.g. "John 21:15-17".', required: true },
    ],
    build: ({ passage }) =>
      `Study ${passage} beneath the English with The Way's connector. In order: read_passage (the text in English and in the original); beneath_the_english (the original word under each English phrase); hidden_distinctions (what the English hides); word_study on the one or two words doing the most work; who_is_acting where it matters who does what; quotation_trace (what it quotes and what quotes it); textual_notes. Then say plainly what the original shows that a reader of English would miss, and mark how certain each point is. Finish with studies_for_passage, and with what the passage shows about God. Run check_quotations on every verse you quote.`,
  },
  ...Object.entries(SKILLS).map(([name, s]) => ({
    name,
    title: s.title,
    description: s.description,
    arguments: [
      {
        name: 'passage_or_topic',
        description: 'The passage, topic, study or claim to work on.',
        required: true,
      },
    ],
    build: async ({ passage_or_topic }, data) =>
      `Work on: ${passage_or_topic}\n\n---\n\n${body(await data.text(path(s.skill)))}`,
  })),
];

export const SKILL_RESOURCES = Object.values(SKILLS).map(({ skill, title, description }) => ({
  uri: `the-way://skills/${skill}`,
  name: skill,
  title,
  description,
  mimeType: 'text/markdown',
  path: path(skill),
}));
