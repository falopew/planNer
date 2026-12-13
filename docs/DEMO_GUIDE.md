# PlanLayer V1 | 3–5 minute demo

Use an isolated checkout for a blank demo. Never clear an existing database.
Use tomorrow and dates later this week so deadlines are still ahead.

1. **0:00 – 0:40 · Settings.** Show 08:00 wake, 8 h sleep, 45 min preparation,
   30 min travel, lunch 12–14 and dinner 18–21. Explain the 16 waking hours.
2. **0:40 – 1:45 · Quick add.** Create University tomorrow 10:00–12:00 at Campus,
   category University. In Notes & recurrence choose Daily. Add a reminder at
   11:00 tomorrow. Add a one-off meeting 11:00–13:00. Click Close.
3. **1:45 – 2:25 · Today → Tomorrow.** Show the 09:30 departure, lunch from
   13:00 and the single 11:00–12:00 conflict. Occupancy is 3 hours, not 4;
   load is 18.75% (rounded in the UI). The reminder occupies nothing. Switch
   to Week and point out virtual copies of the lecture.
4. **2:25 – 3:45 · Tasks.** Create COMP assignment due in three days at 23:59,
   180 min, high priority. Allow splitting, minimum 45 min. Suggest, Reject,
   suggest again. Explain the score, then accept. The planner prefers one
   session if one fits. Visit the precise date shown in the preview. Show
   the new task block, smaller gap and increased load.
5. **3:45 – 4:45 · Insights.** If no history, add a one-hour Sport event
   yesterday at 19:00. Compare 7 and 30 days. Only dates through today count.
   Explain why planned time is not a productivity score. Complete the task
   and check future work disappears.

## QA checklist

- Start twice; existing events, reminders, series and preferences persist.
  Check the empty states before adding sample data.
- Edit and cancel a series; cancel a deletion. Confirm deletion only on a
  disposable test entry. Verify long names and multiple reminders at one time.
- Change wake to 10:00; verify a free window can end next day at 02:00.
  Reset to 08:00. Try lunch longer than its window; settings must not save.
- Block lunch fully; check the warning. Add overlapping and adjacent events.
  Confirm only actual overlaps warn, and week totals don't duplicate them.
- Make two 60 min windows before a 120 min deadline, with no other free time.
  An unsplittable task cannot fit. Enable splitting with 45 min minimum and
  accept. Unschedule one block and verify partial status; then reschedule.
- Keep a proposal open, add an overlapping event in a second tab, then try
  Accept. Expect rejection, no partial writes. Refresh the browser.
- Complete and cancel tasks; restore one. Verify future blocks are released.
  Check Insights shows completed work by completion date and due-date status
  separately. Check Quick add, Calendar, Tasks and Settings at a narrow width.
- Stop with Ctrl+C and restart. Recheck data, counts, conflicts and profiles.
