# The Way: Bible study for your AI

Gives an AI assistant Scripture to look up, so it does not have to remember it: five English translations, the Hebrew and Greek under every verse, word studies, and a check on every quotation. Free, with no account.

It holds the address of a [public connector](https://the-way.lewy.au/mcp) and four skills:

| Skill | For |
|---|---|
| answer-from-scripture | a question about the Bible or the faith |
| study-a-passage | preparing a study, sermon or group notes |
| study-a-word | what a Hebrew or Greek word means where it stands |
| check-a-bible-study | testing something already written |

## Install

**Claude Code**

```
/plugin marketplace add ding0t/the-way-plugin
/plugin install the-way@the-way
```

For one repository only, run `claude plugin install the-way@the-way --scope project` inside it.

**Claude on the web and desktop, ChatGPT, GitHub Copilot and others:** [Use this with your AI](https://the-way.lewy.au/about/use-with-your-ai/) gives the steps for each.

## What it sends

Your assistant sends the connector the references and searches it looks up, and the quotations it checks. The connector logs each request to find faults.

## Licence

The skills are MIT. The site's studies are CC BY 4.0. Each Bible text and data source keeps its own licence, and the connector names it with every answer. The studies are one author's and carry no authority beyond the Scripture they cite.

Made in [bible_studies](https://github.com/ding0t/bible_studies); report a problem [there](https://github.com/ding0t/bible_studies/issues).
