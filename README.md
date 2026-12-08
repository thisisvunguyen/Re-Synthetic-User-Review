# Synthetic User Review

Find confusing steps in a real estate design before you build it. This Codex skill walks through your design from the point of view of different fictional people. It helps you decide what to improve and what to check with real users.

## How a review works

```mermaid
flowchart TD
    Design["Share a design"] --> People["The skill selects at least five personas"]
    People --> Walkthrough["Walk through the design"]
    Walkthrough --> Next["See what to improve and test"]
```

Share a prototype, screenshots, or a written description. You can name a user group, such as renters or private landlords. The skill selects at least five relevant personas from that group. If you leave the group open, it uses the design and your brief to identify the audience and select relevant profiles.

You can give everyone the same task, such as asking for a viewing, or give them a goal and let them explore different paths.

## What that looks like

In a fictional rental prototype, sending a viewing request takes you back to the listing without a confirmation. A renter might wonder whether the request went through and send it again. In a usability test, you could ask real renters, “What do you think happened after you pressed Send?”

The missing confirmation is something you can see in the design. The possible reaction is something to check with real people.

## What you get

- **A PDF to share** with the team, showing what worked, where people might get stuck, and which screens were checked.
- **Editable notes** you can reuse in a ticket, a design brief, or a plan for testing with real users.

## Try it in Codex

Open this repository as a Codex project and ask:

> Use $re-synthetic-user-review to review this rental prototype. Can someone request a Saturday viewing and tell whether it was sent? [Paste your design link.]

[Skill instructions](.agents/skills/re-synthetic-user-review/SKILL.md) · [Report template](.agents/skills/re-synthetic-user-review/references/review-template.md) · [PDF guide](.agents/skills/re-synthetic-user-review/references/pdf-delivery.md)

## More context

See the workflow, a rental enquiry walkthrough, and an example report on the [Synthetic User Review Miro board](https://miro.com/app/board/uXjVEIVi3zo=/). You’ll need access to the board in Miro.
