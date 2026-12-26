---
name: ankyr-animation
description: Plan, diagnose or refine 2D and 3D character acting and body mechanics, especially Blender animation, rigs, IK/FK, skinning, hand and foot contacts, gait, transitions, clothed characters and multi-angle review. Use for stiff or clumsy motion, slips, bad weight transfer, retiming, character-specific pose studies and reusable motion workflows.
---

# Animate character motion

## Foundation

Follow the nearest `AGENT.md`, project rules and project skills before these defaults. Use bundled reviewers where supported. Skip project initialization when the same roles already exist.

Follow the requested mode. For research or critique, give evidence, alternatives and a test without editing a shot. For animation, work on a versioned copy and verify the change. Keep the answer short when budget is limited. Never assume access to a prior character, file or add-on. Use the current project's rules and cartoon or realism target.

## Start small

1. Identify the intention, first weak beat, protected contacts, body plan, load, constraints, camera, units, fps and frame origin. Inspect available inputs first. Ask only for missing information that materially changes the decision. A single view supports limited depth claims.
2. Mark arrival, load, lift, release and next support for each relevant patch. Sketch the head, chest, pelvis, supporting limb and free hand. Choose the gait and remaining time from the task. Apply human evidence cautiously to animals, unusual proportions, prosthetics and mechanisms.
3. Isolate the cause. Test a fixed view, bare rig, mesh, costume and shot camera separately. Distinguish body mass, skin weights and control influence. Check pivots, roll, reach, poles, parent space, locks, constraints, actions and NLA before adding keys. Avoid a fresh rig when an existing control suffices.
4. Preserve the baseline. Change one cause and only its necessary dependencies. Use target space for a held contact or FK for an arc when useful. Match evaluated world transforms before switching. Protect region changes such as heel to toe. Retime audio, targets, camera and secondary caches where affected.
5. Compare at normal speed by time and inspect poses by matching events. Check profile, front, rear, top and obliques as relevant. Review the production lens again. Inspect evaluated patches against actual surfaces, re-open any saved output, and test exported playback. Record only the checks performed. Identify residual issues and the next smallest test. Never infer forces from proximity or true mass center from a root marker.

## Load only the relevant reference

- [Reference, gesture and acting](references/observation.md) for drawing from multiple angles, pose intent, body differences or acting.
- [Forces and upper-body mechanics](references/mechanics.md) for support, muscle action, mass, hip/chest phase, spine, shoulder, neck and gaze.
- [Gaits and transitions](references/locomotion.md) for foot mechanics, stealth, walk, run, crouch, lateral movement, acceleration, stops or turns.
- [Hands and materials](references/contact.md) for digits, palm, grips, bracing, cloth, armor and gear.
- [Skeleton and rigging](references/rigging.md) for control layout, IK/FK, skinning, corrective shapes and Blender tools.
- [Timing, diagnostics and delivery](references/polish.md) for spacing, springs, retiming, contact measurements, symptoms, specialist roles and file review.
- [Review protocol](references/review.md) for short independent critiques, rules and limited-budget work.
- [Shot record](assets/shot.md) for a copyable brief and handoff. Preserve project notes outside this skill.

## Optional local tools

Use [motion_workbench.py](scripts/motion_workbench.py) for project setup or diagnostic measurements. Run its help before first use. With project setup requested, preview with `python motion_workbench.py init ./shot --preview` then initialize with an appropriate host. Never initialize a project just to critique a pose. The tool creates scoped rules, six reviewer definitions per client and templates. Existing files stay intact. Profiles are templates until initialized in a supporting host.

Sample a single declared contact with Blender from a trusted copy, one marker and an optional rigid surface frame. For raw CSV use `python motion_workbench.py summarize track.csv --fps 24` with the real fps and columns frame,x,y,z. Keep coordinates in unscaled scene units. Do not infer forces, collision clearance or stance automatically. Use the current host's permission rules for any delegated work. Prefer a single review pass and avoid automatic teams.
