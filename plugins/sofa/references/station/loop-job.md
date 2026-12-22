# Your loop job

These steps are for a role whose role file gives a `/loop` command. The command names the run of your role. Give the full command, because `/loop` with only a period runs the maintenance prompt of Claude Code. That prompt continues open work, works on the PR of the branch and cleans up code, and none of that is the work of your role.

The first words of the command are its prompt up to the first `:`, for example `loop run of feedback`. Your loop job is the job whose prompt starts with these words. `CronList` shows only the first 80 characters of a prompt, so compare only the first words.

When your role files now give another watch in place of the loop, for example a `Monitor` or the `TASK`s of the chat-connector, you need no loop job. Then do only steps 1 and 5, and in step 5 delete also your loop job.

1. Run `CronList`.
2. When no job is your loop job, run the `/loop` command of your role file, with its full prompt. `/loop` can tell you to do the run now. When you did a run in this turn, do not do a second one.
3. When more than 1 job is your loop job, keep 1 and delete the others with `CronDelete`.
4. Run `CronList` again. When your loop job is not there, delete nothing and send `BLOCKED · team` with the error.
5. Read each other job in the last list. Delete with `CronDelete` each job with the prompt `<<autonomous-loop>>`, and each job that asks for the run of your role in other words, for example an old job that names `timer.<role>`, because it does your run a second time. Never delete the job `sofa keep-alive` or a job that another rule told you to make.
