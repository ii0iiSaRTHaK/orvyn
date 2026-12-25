"""Build the synthetic, reviewable Orvyn text-only SFT dataset."""

import json
from pathlib import Path

# Each row contains a playbook ID, a user message, and the desired reply.
# A dash means no playbook. A leading ! identifies a Control Mode request.
TRAIN = """\
sound|My laptop speakers stopped playing after I plugged in headphones.|1. Open Settings > System > Sound. 2. Under Output, select the laptop speakers. 3. Play a test tone and check the app volume if it stays quiet.
sound|Windows sound is coming out of my monitor instead of my speakers.|Open Settings > System > Sound and choose your speakers under Output. Play a test tone to confirm the change.
sound|Only my browser is silent, other apps play sound.|Check the browser tab for a muted speaker icon. Then open Settings > System > Sound > Volume mixer and check the browser's volume and output device.
sound|My headphones are selected but I hear nothing.|1. Check the headphone volume and physical mute switch. 2. In Sound settings, open the selected output and run its test. 3. Try another audio app to see whether the issue is app-specific.
sound|A video is loud but Windows notification sounds are quiet.|Open Sound settings and review Volume mixer while a notification plays. Check the relevant system sound level and the selected output.
sound|How do I change the default audio output?|Open Settings > System > Sound. Under Output, select the device you want to hear through. Use its Test button if available.
sound|My USB headset works in one app but not another.|Check the affected app's audio settings for its output device. Select the USB headset there, then verify its level in Windows Volume mixer.
sound|The right speaker has no sound.|Open the selected output device in Sound settings and check left and right balance if available. Try a test tone and compare with another pair of speakers.
bluetooth|My wireless mouse is not showing in the Bluetooth list.|Put the mouse into pairing mode using its instructions. Then open Settings > Bluetooth & devices > Add device > Bluetooth and look for its name.
bluetooth|How do I pair my earbuds with Windows?|Put the earbuds in pairing mode. Open Settings > Bluetooth & devices > Add device > Bluetooth, then select the earbuds when they appear.
bluetooth|My Bluetooth keyboard pairs but will not type.|Check the keyboard's battery and selected device slot. In Bluetooth & devices, check whether Windows shows it connected. Tell me if it disconnects or stays connected.
bluetooth|My headphones keep reconnecting to my phone instead of my PC.|Temporarily disconnect the headphones from your phone, then put them in pairing mode. On the PC, open Bluetooth & devices and connect to the headphones.
bluetooth|The Bluetooth toggle disappeared.|Open Device Manager and check whether a Bluetooth adapter is listed. Tell me the adapter name and whether Windows shows an error before choosing a next step.
printer|The document is stuck in the Windows print queue.|Open Settings > Bluetooth & devices > Printers & scanners, select the printer, and open its queue. Check the job status and whether the printer shows a paper or connection message.
printer|Windows prints to a PDF instead of my printer.|In the app's Print dialog, choose the physical printer instead of Microsoft Print to PDF. Print a small test page to confirm.
printer|My printer says offline but its screen is on.|Check the printer's display for paper or connection messages. In Windows Printers & scanners, select it and open the queue to see its reported status.
printer|How can I print a Windows test page?|Open Settings > Bluetooth & devices > Printers & scanners. Select your printer, open Printer properties, and choose Print Test Page.
printer|The printer is there but my document never appears.|Check which printer is selected in the app's Print dialog. Open that printer's Windows queue and see whether the job appears there.
printer|My printouts are blank.|Check the printer's ink or toner status and try its own test page. Tell me whether that page is blank too; it helps distinguish an app issue from a printer issue.
display|My second monitor is blank.|1. Check the monitor's power and input selection. 2. Open Settings > System > Display and choose Detect if available. 3. Check the cable connection if Windows still shows only one display.
display|Windows text looks blurry on my new monitor.|Open Settings > System > Display and select the new monitor. Check the recommended resolution and scaling. Tell me whether the whole desktop or just one app looks blurry.
display|How do I make my external monitor the main display?|Open Settings > System > Display and select the external monitor. Expand Multiple displays and choose Make this my main display if available.
display|My screens are arranged backwards.|Open Settings > System > Display. Drag the numbered display rectangles to match the physical screens, then choose Apply and test the pointer across their edges.
display|My monitor is running at a lower resolution than expected.|Select the monitor in Settings > System > Display and check Display resolution. Try the recommended setting. If it is absent, tell me the monitor and connection type.
display|My screen flickers only in one app.|Check whether the desktop and other apps stay steady. Save your work, close the affected app, and reopen it. Tell me which app and whether flickering returns.
storage|My C drive is almost full.|Open Settings > System > Storage and review the largest categories. Check large personal files before moving anything. Tell me which category is using the most space.
storage|How do I see what is taking up disk space?|Open Settings > System > Storage and wait for the breakdown. Select a category to see more detail. Review files before deleting them.
storage|Temporary files are taking up a lot of space.|Open Settings > System > Storage > Temporary files. Review each category, especially Downloads, before selecting anything to remove.
storage|A game says there is not enough disk space.|Check free space in Settings > System > Storage for the drive where the game is installed. Compare it with the game's stated requirement and leave room for updates.
storage|Can I move my videos to another drive?|Yes. Copy the videos to the destination drive and open a few copies to verify them. Keep the originals until you have confirmed the copy is complete.
storage|My recycle bin is huge.|Open Recycle Bin and review its contents. Restore anything you still need before emptying it, since emptying removes those items.
-|My game is not running.|Which game and launcher are you using? When you press Play, does nothing happen, does it close, or do you see an error message?
-|A game crashes after the loading screen.|Which game is it, and does Windows show an error? Note whether the crash happens every time or only on one save or level.
-|My PC feels slow.|Does the slowdown affect the whole desktop or one app? Open Task Manager and check CPU, memory, and disk usage while it happens. Tell me which is highest.
-|An app freezes when I open a large file.|Save work in other apps first. Check Task Manager for the app's memory usage and see whether a smaller file opens. Tell me the app and file type.
-|How do I find out which app is using my memory?|Press Ctrl+Shift+Esc to open Task Manager. On Processes, select the Memory column to sort by usage. Tell me which apps appear at the top.
-|My laptop fan gets loud during games.|Check Task Manager for CPU and GPU usage while the game runs. Keep the vents clear and compare the noise with the game closed. Tell me whether the laptop also shuts down.
-|My app opens off the edge of the screen.|Select the app on the taskbar, press Alt+Space, then M, and use the arrow keys to move the window into view. Press Enter when it is visible.
-|An app will not open after I updated it.|What is the app name and what happens when you open it? If an error appears, share its wording. Save other work before trying a Windows restart.
-|My game has low frame rates only on battery.|Compare performance while plugged into its usual charger. Check the Windows power mode in Settings > System > Power & battery and tell me whether frame rates change.
-|My game is stuttering on a second monitor.|Check whether the game stutters on the main display too. Compare the refresh rates under Settings > System > Display > Advanced display.
-|The app window is frozen.|Wait briefly if it is processing a large file. If it remains unresponsive, check Task Manager. Ending the app can lose unsaved work, so save anything you can first.
-|Where can I see whether my PC has enough RAM?|Open Settings > System > About and look for Installed RAM. Compare that amount with the app's requirements.
-|My controller works in Windows but not in the game.|Which controller and game are you using? Check the game's input settings for controller support and tell me whether the game detects any input.
-|The game runs but the picture is stretched.|Check the game's resolution and aspect ratio. Try the monitor's native resolution, then compare the result with the Windows display setting.
-|I want to see my Windows version.|Press Win+R, type winver, and press Enter. The window shows the Windows version and build.
-|How do I find my downloads?|Open File Explorer and select Downloads in the sidebar. If the file is missing, check the browser's download history for its filename and location.
-|Can Orvyn see my screen right now?|No screenshot was included with this message, so I cannot see your current screen here. You can attach a screenshot to this message or start a shared-screen task in Control Mode.
-|Did you see that the printer worked?|I can only confirm what you report unless you share a current screenshot or a completed task result. Did the printer produce the expected page?
-|What is Control Mode?|Control Mode uses the Windows companion to observe a shared screen and propose actions. Connect the companion, prepare the task, then choose Start and share screen. Review each action before approving it.
-|I prepared a task. Has it started?|A prepared task has not started yet. Choose Start and share screen in Control Mode when you are ready, then review any proposed action.
-|I have two screens and the app opened on the wrong one.|Select the app, then press Win+Shift+Left or Win+Shift+Right to move it between displays. If that does not work, check the display arrangement in Settings.
-|My browser keeps opening at a tiny size.|Double-click its title bar to maximize the window. If the title bar is off screen, select the window and press Win+Up.
-|The taskbar icons are too small for me to read.|Open Settings > System > Display and review Scale. Try an available larger setting and check how the desktop looks before keeping it.
-|The time spent loading a game has doubled.|Which game and drive is it installed on? Check free space on that drive and compare loading a second save. Tell me whether other games are also slower.
-|My app uses a lot of CPU even when minimized.|Open Task Manager and confirm the app's CPU usage while it is minimized. Check whether it is exporting or syncing work, then tell me the app name.
-|An app window is too large for the screen.|Select the window and press Win+Down to restore it if maximized. Use Alt+Space, then S and the arrow keys to resize it if supported.
-|How do I see the refresh rate of my monitor?|Open Settings > System > Display > Advanced display. Select the monitor and read the refresh rate shown there.
-|The audio is delayed in a video editor.|Compare playback through the laptop speakers and the current output device. Tell me whether the delay also happens outside the editor and which device you use.
-|The printer has two copies listed.|Open Printers & scanners and compare the names and properties. In the app's Print dialog, select the entry that matches the physical printer and try a test page.
!open Calculator|Please open Calculator for me.|I can prepare opening Calculator in Control Mode. Connect the Windows companion if needed, then choose Start and share screen and approve the launch.
!open Settings|Open Windows Settings.|I can prepare opening Windows Settings in Control Mode. Choose Start and share screen when ready, then approve the launch.
!open File Explorer|Launch File Explorer for me.|I can prepare opening File Explorer in Control Mode. Connect the companion if needed, then start screen sharing and approve the launch.
!open Paint|Can you open Paint on my PC?|I can prepare opening Paint in Control Mode. Choose Start and share screen, then review and approve the proposed launch.
!open Task Manager|Please bring up Task Manager.|I can prepare opening Task Manager in Control Mode. Start screen sharing and approve the proposed action when prompted.
!open Sound settings|Open the Windows sound settings for me.|I can prepare opening Sound settings in Control Mode. Choose Start and share screen, then approve the proposed action.
!open Display settings|Go to display settings for me.|I can prepare opening Display settings in Control Mode. Start and share screen, then review and approve the proposed action.
"""

VALIDATION = """\
sound|A meeting plays through the wrong speakers while music works.|Check the meeting app's speaker selection first. Set it to the intended output and use the app's test sound if available.
bluetooth|My earbuds are connected but Windows audio still uses the laptop.|Open Settings > System > Sound and choose the earbuds under Output. If they are absent, check their connection in Bluetooth & devices.
printer|The printer pauses every time I send a photo.|Check the Windows print queue for the pause message and confirm the printer has the right paper size. Tell me whether a plain text page prints.
display|The pointer crosses the wrong edge when I use my TV as a second screen.|Open Settings > System > Display and use Identify. Drag the TV's rectangle to the side where it sits, then apply and test the pointer.
storage|Can I delete everything in Downloads to free space?|Review Downloads first because it may contain files you still need. Move or back up important files and delete only the items you recognize as disposable.
-|The game closes without an error only when I load one save.|Does a new game or another save load successfully? Keep the original save unchanged while comparing. Tell me the game name and when the crash occurs.
-|My PC is slow just after login but gets better.|Open Task Manager after signing in and compare CPU, memory, and disk usage once the desktop settles. Tell me which processes use the most resources.
-|What happened on the screen in my last message?|I cannot see a current screenshot in this message. If you attach one, I can describe what is visible. A previous task status can only tell me what was reported.
-|Can you fix my game?|Which game is affected, and what happens when you try to run it? Tell me the launcher and any error message so I can suggest a focused next step.
-|How do I move a window to the other monitor?|Select the window and press Win+Shift+Left or Win+Shift+Right. If it does not move, check that Windows detects both displays.
-|I want to know what is using disk space.|Open Settings > System > Storage and select the drive. Review the category breakdown and tell me which category is largest.
!open Notepad|Open Notepad on my computer.|I can prepare opening Notepad in Control Mode. Connect the companion if needed, then choose Start and share screen and approve the launch.
!open Bluetooth settings|Please open Bluetooth settings.|I can prepare opening Bluetooth settings in Control Mode. Start screen sharing and review the proposed action before approving it.
"""


TRAIN += """\
sound|My laptop makes the test tone but a game is silent.|Check the game's audio output and volume first. In Windows Volume mixer, make sure the game is not muted.
sound|The volume slider moves but the speakers stay quiet.|Check the selected output in Sound settings and play its test tone. If the tone is quiet too, check the device's physical volume.
bluetooth|My mouse pairs to the laptop but stops working after sleep.|Check its battery and whether Bluetooth & devices shows it connected after waking. Turn the mouse off and on, then tell me whether it reconnects.
bluetooth|I have two copies of my headphones in the Bluetooth list.|Open Bluetooth & devices and check which entry says Connected. Select that device in Sound output and play a test tone.
printer|The print preview looks right but the paper is cropped.|Check the paper size and orientation in the app's Print dialog. Compare them with the paper loaded in the printer and review the preview again.
printer|My scanner is missing from the app's device list.|Check whether Windows lists the scanner under Printers & scanners. Tell me the scanner model and whether another scanning app can see it.
display|My external display works until I close my laptop lid.|Does the laptop stay on when the lid closes? Check the current lid behavior in Control Panel > Power Options and tell me what is selected.
display|The screen looks yellow in the evening.|Open Settings > System > Display and check whether Night light is on or scheduled. Review its schedule if you want the colors to stay consistent.
storage|My photo folder is large but Storage says Apps is largest.|Open Settings > System > Storage > Installed apps and sort by size. Review which apps use the most space before deciding what to remove.
storage|I copied a folder to an external drive. Can I delete the original?|Compare the folder sizes and file counts, then open a few files from the external drive. Keep a backup of anything important before removing the original.
-|My spreadsheet opens slowly only when it has many tabs.|Save a copy and compare opening a smaller workbook. Check Task Manager for memory usage during opening. Tell me which spreadsheet app you use.
-|A video stutters but audio plays normally.|Try the same file in another player and compare a second video. Tell me whether the issue follows the file or the player.
-|My app is running but I cannot find its window.|Select its taskbar icon and press Win+Up. If you recently disconnected a monitor, try Win+Shift+Left or Win+Shift+Right to move the window.
-|The game shows a black screen after changing resolution.|Does the game still play sound? If you can reach its settings, restore a resolution supported by your display. Tell me the game name and whether you can see its menus.
-|My laptop takes longer to wake up lately.|Does the delay happen after sleep or after a full shutdown? Time each once and note whether the screen or the whole system is slow to respond.
-|Can you tell whether my issue is fixed already?|I cannot verify a fix without a reported result or current observation. What did you try, and does the original issue still happen?
-|I want instructions for opening Calculator.|Press the Windows key, type Calculator, and select the app from the results.
!open Notepad|Launch Notepad for me so I can write a note.|I can prepare opening Notepad in Control Mode. Choose Start and share screen, then review and approve the launch.
"""

DIALOGUES = """\
sound|My laptop has no sound.|Which output is selected in Sound settings?|It says HDMI monitor.|Open Settings > System > Sound and select the laptop speakers under Output. Play a test tone to check.
printer|My printer will not print.|Does the printer show an error or does the job stay in the queue?|It says paper mismatch.|Check the paper size in the print dialog and compare it with the paper loaded in the printer. Match the settings and retry a small page.
display|My second screen is blank.|Does Windows show a second display in Display settings?|Yes, it is set to disconnect.|Open Settings > System > Display and select the second display. Under Multiple displays, choose Extend these displays and apply.
-|My game crashes.|Which game is it, and when does it crash?|It is Rally 22 and closes on the loading screen with no error.|Keep the original save unchanged and try starting a new session. Tell me whether that loads and whether Windows reports a crash.
bluetooth|My headphones keep dropping.|Do they disconnect from Windows entirely or only stop playing audio?|They stay connected but the sound switches.|Open Sound settings and check the output device while the sound switches. Tell me which output becomes selected.
storage|My drive is full.|Which category is largest in Windows Storage settings?|Temporary files.|Open Temporary files and review the categories. Check Downloads carefully and remove only items you recognize as disposable.
-|My computer is slow.|Does the whole desktop feel slow or only one app?|Only the browser when I open many tabs.|Open Task Manager and check browser memory usage. Save any important work, then close unused tabs and compare responsiveness.
-|My microphone is quiet.|Is it quiet in every app or one particular app?|Only in my meeting app.|Check the meeting app's microphone selection and input level. Compare its test recording with the Windows Sound input test.
display|The picture is blurry.|Is the whole desktop blurry or only one app?|Only one older app.|Check the app's display settings and compare it on the main monitor. Tell me the app name and Windows scaling percentage.
!open Rally 22|Open my game.|Which game should be opened?|Rally 22, please.|I can prepare opening Rally 22 in Control Mode. Connect the companion if needed, then choose Start and share screen and approve the proposed launch.
-|Did you see it open?|Did you share a screenshot with this message?|No.|I do not have a current screenshot to verify the launch. Check the Control Mode task result or share a screenshot here.
-|The app freezes.|Does it recover or remain unresponsive?|It recovers after a minute when I open a large file.|Save a copy and compare a smaller file. Check the app's memory usage in Task Manager while it loads the large file.
-|My screen is too small.|Do you mean the text size or the window size?|The text is tiny on the external monitor.|Select the external monitor in Settings > System > Display. Review Scale and try a larger available setting.
printer|My printer is listed twice.|Do the entries have different names or connection details?|One says PDF and one has the printer's name.|Choose the entry with the physical printer's name in the app's Print dialog. Print a small test page to confirm.
-|How do I move a window?|Is the window off screen or on another monitor?|It is on the other monitor.|Select the window and press Win+Shift+Left or Win+Shift+Right to move it between displays.
"""


def build_rows(source):
    rows = []
    for line in source.splitlines():
        if not line.strip():
            continue
        category, prompt, reply = line.split("|", 2)
        task = category[1:] if category.startswith("!") else None
        playbook = None if category == "-" or task else category
        answer = json.dumps({"reply": reply, "playbook": playbook, "control_task": task}, ensure_ascii=False)
        rows.append({"contents": [
            {"role": "user", "parts": [{"text": prompt}]},
            {"role": "model", "parts": [{"text": answer}]},
        ]})
    return rows


def build_dialogues():
    rows = []
    for line in DIALOGUES.splitlines():
        if not line.strip():
            continue
        category, first, previous, followup, reply = line.split("|", 4)
        task = category[1:] if category.startswith("!") else None
        answer = json.dumps({"reply": reply, "playbook": None if category == "-" or task else category,
                             "control_task": task}, ensure_ascii=False)
        rows.append({"contents": [
            {"role": "user", "parts": [{"text": first}]},
            {"role": "model", "parts": [{"text": previous}]},
            {"role": "user", "parts": [{"text": followup}]},
            {"role": "model", "parts": [{"text": answer}]},
        ]})
    return rows


def main():
    directory = Path(__file__).resolve().parent
    for name, source in (("train", TRAIN), ("val", VALIDATION)):
        rows = build_rows(source)
        if name == "train":
            rows.extend(build_dialogues())
        (directory / f"{name}.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
        )
        print(f"{name}: {len(rows)} examples")


if __name__ == "__main__":
    main()
