---
title: "Use This with Your AI"
category: "other"
description: "How to connect Claude, ChatGPT, GitHub Copilot or another AI assistant to this site's Bible texts, Hebrew and Greek data and studies, so that it looks Scripture up and checks its quotations before it answers."
tags: ["reference", "data"]
draft: false
date_created: 2026-12-30
date_modified: 2027-01-02
ai_provider_models:
  - anthropic/claude-opus-5.6
---

# Use This with Your AI

**In one sentence:** Give your AI assistant one web address and it can look up Scripture, the Hebrew
and Greek under it and the studies on this site, and check each quotation before it answers you.

An AI assistant quotes the Bible from memory, and its memory is often nearly right. Connected to this
site, it can read the verse first. It is free, and needs no account and no download.

The address is:

```
https://the-way.lewy.au/mcp
```

## Choose your assistant

| You use | What to add | Time to set up |
|---|---|---|
| [Claude](#claude) on the web or desktop | The address | A few clicks |
| [Claude Code](#claude-code) | A plugin: the address and four study skills | Two commands |
| [ChatGPT](#chatgpt) on the web | The address | A few clicks, on plans that allow it |
| [GitHub Copilot](#github-copilot-in-vs-code) in VS Code | The address | One link |
| [Another assistant](#another-assistant) | The address, or a page to read | Varies |

Menus move. If a name below has changed, look for "connectors", "plugins" or "MCP servers" in your
assistant's settings.

### Claude

1. Open **Customize**, then **Connectors**.
2. Choose **+**, then **Add custom connector**.
3. Paste the address, name it **The Way**, and continue.
4. In a chat, choose **+** and turn The Way on under **Connectors**.

This works on every plan, and a Free plan allows one custom connector. On a Team or Enterprise plan, an
owner adds it first. See [Claude's own guide](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp).

To add the study skills as well, open **Customize**, then **Plugins**, choose **Add marketplace**, and
enter `ding0t/the-way-plugin`. Install **the-way** from it.

### Claude Code

```
/plugin marketplace add ding0t/the-way-plugin
/plugin install the-way@the-way
```

To use it in one repository only, run this in that repository's folder:

```bash
claude plugin install the-way@the-way --scope project
```

### ChatGPT

1. On the web, open **Plugins**, choose **+**, then **Add custom MCP server**.
2. Paste the address, name it **The Way**, and choose no authentication.
3. Read the warning about custom servers, and accept it if you are content to go on.

OpenAI [confirms this](https://help.openai.com/en/articles/12584461) for Business, Enterprise and Edu
plans on the web. On other plans, look for the option. If it is missing, use
[the page to read](#another-assistant).

### GitHub Copilot in VS Code

Open this link with VS Code installed, and choose **Install**:

[Add The Way to VS Code](vscode:mcp/install?%7B%22name%22%3A%22the-way%22%2C%22type%22%3A%22http%22%2C%22url%22%3A%22https%3A//the-way.lewy.au/mcp%22%7D)

Or run **MCP: Add Server** from the command palette, choose **HTTP**, and paste the address. Then use
Copilot's chat in **Agent** mode.

To have the study skills too, install the plugin from `https://github.com/ding0t/the-way-plugin` with
VS Code's **install a plugin from source**.

Microsoft 365 Copilot takes a connector only from an organisation's administrator, who can use the
same address.

### Another assistant

Any assistant that takes a remote MCP server can use the address. The type is **Streamable HTTP** (some
call it HTTP), with no sign-in.

If yours takes no connectors but can open web pages, start your chat with this:

```
Read https://the-way.lewy.au/llms.txt and answer from that site. Open the pages you need, quote
Scripture only from text you have opened, and name the translation.
```

It can read the studies that way. It cannot run the word studies or check its quotations.

## Try it

Ask one of these:

- Using The Way, what does John 21:15-17 show in Greek that the English hides?
- Using The Way, how can I be sure I am saved?
- Check the Bible quotations in this sermon with The Way: (paste it)
- Using The Way, help me prepare a group study on Philippians 2:1-11.

Then look for two signs that it worked. Your assistant should show that it used The Way, and each verse
should name its translation. If it answers without looking anything up, say "look it up with The Way".

## What it can do

- **Read a passage** in the Berean Standard Bible, World English Bible, American Standard Version, King
  James Version and unfoldingWord Literal Text, with the Hebrew or Greek and the Septuagint.
- **Check quotations** against those translations, and give the right words where they differ.
- **Study a word**: where it is used, how often, and how it is translated.
- **Follow a quotation** from the New Testament to the Old.
- **Find the studies** on this site that treat a question or a passage.

The ESV, NIV and other copyrighted translations are not here, so it cannot check their wording. It
will say so.

## The four study skills

A skill is a set of instructions your assistant follows. The plugin adds four:

| Skill | For |
|---|---|
| [Answer from Scripture](https://the-way.lewy.au/skills/answer-from-scripture/SKILL.md) | A question about the Bible or the faith |
| [Study a passage](https://the-way.lewy.au/skills/study-a-passage/SKILL.md) | A study, a sermon or group notes |
| [Study a word](https://the-way.lewy.au/skills/study-a-word/SKILL.md) | What a Hebrew or Greek word means where it stands |
| [Check a Bible study](https://the-way.lewy.au/skills/check-a-bible-study/SKILL.md) | Testing something already written |

Without the plugin, you can paste any of them into a chat.

## Keep testing it

Looking a verse up makes the words right. The explanation around it is still the assistant's, and it
can be wrong. Do as the Bereans did, and examine the Scriptures for yourself (Acts 17:11).
[Guiding AI in Bible Study](../resources/guiding-ai-in-bible-study.md) shows how, and
[Spot the Mistake](../resources/spot-the-mistake.md) gives practice.

The studies here are one author's, and carry no authority beyond the Scripture they cite
([Statement of Faith](statement-of-faith.md)).

Your assistant sends the connector what it looks up and the quotations it checks. The connector keeps
a log of requests, which is how faults are found.

## Work with the whole database

The Bible database behind this site can be
[downloaded](https://github.com/ding0t/bible_studies/releases/tag/bible-text-0.26.0) and used offline. It
includes this site's own [dictionary of Hebrew and Greek](../dictionary.md), which is also there as a small file by itself.
[Getting Started](../resources/getting-started.md) is for people who want to run the tools themselves.
