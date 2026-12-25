"""Read-only Windows observations for the support workspace."""
import base64
import io
import os
import re
import subprocess

from desktop import Desktop

SCRIPTS = {
    "crashes": """
        @(Get-WinEvent -FilterHashtable @{LogName='Application';Id=1000;StartTime=(Get-Date).AddDays(-7)} -MaxEvents 15 -ErrorAction SilentlyContinue |
          ForEach-Object { @{label=[string]$_.Properties[0].Value; time=$_.TimeCreated.ToUniversalTime().ToString('o'); detail='Application error'} }) |
          ConvertTo-Json -Depth 4 -Compress
    """,
    "audio": """
        @(Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue |
          Select-Object -First 40 | ForEach-Object { @{label=$_.FriendlyName; detail=$_.Status} }) |
          ConvertTo-Json -Depth 4 -Compress
    """,
    "target": """
        Start-Sleep -Seconds 5;
        Add-Type -AssemblyName UIAutomationClient;
        Add-Type -AssemblyName UIAutomationTypes;
        $root=[System.Windows.Automation.AutomationElement]::FocusedElement;
        if($root) {
          $walker=[System.Windows.Automation.TreeWalker]::ControlViewWalker;
          for($i=0;$i -lt 12;$i++) {
            $parent=$walker.GetParent($root);
            if(!$parent -or $parent.Equals([System.Windows.Automation.AutomationElement]::RootElement)) {break}
            $root=$parent;
          }
          $all=$root.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition);
          $items=@(for($i=0;$i -lt [Math]::Min(250,$all.Count);$i++) {
            try {
              $c=$all.Item($i).Current; $r=$c.BoundingRectangle;
              if($c.Name -and !$c.IsOffscreen -and !$r.IsEmpty -and $r.Width -gt 0 -and $r.Height -gt 0 -and !$c.IsPassword) {
                @{label=$c.Name; x=[int]$r.X; y=[int]$r.Y; width=[int]$r.Width; height=[int]$r.Height}
              }
            } catch {}
          });
          $items | ConvertTo-Json -Depth 4 -Compress
        }
    """,
}


def observe(kind, target=""):
    if kind == "capture_display":
        if os.name != "nt" or not isinstance(target, str) or not target.isdecimal():
            raise ValueError("Choose a Windows display to capture.")
        from mss import mss
        from PIL import Image
        try:
            with mss() as capture:
                index = int(target)
                if not 1 <= index < len(capture.monitors):
                    raise ValueError("That display is no longer available. Refresh the display list.")
                raw = capture.grab(capture.monitors[index])
                image = Image.frombytes("RGB", raw.size, raw.rgb)
                image.thumbnail((1280, 1280))
                buffer = io.BytesIO()
                image.save(buffer, format="JPEG", quality=78)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("Display capture needs the updated Windows companion.") from exc
        return {"name": f"Display {index}", "data": "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()}
    if kind == "displays":
        if os.name != "nt":
            raise ValueError("PC observations require the Windows companion.")
        try:
            from mss import mss
            with mss() as capture:
                return {"kind": kind, "items": [
                    {"label": f"Display {index}", "index": index,
                     "detail": f"{monitor['width']} × {monitor['height']} at {monitor['left']}, {monitor['top']}"}
                    for index, monitor in enumerate(capture.monitors[1:], 1)]}
        except Exception as exc:
            raise ValueError("Display information needs the updated Windows companion.") from exc
    if not isinstance(kind, str) or kind not in SCRIPTS or not isinstance(target, str) or len(target) > 100:
        raise ValueError("Choose a supported observation.")
    if os.name != "nt":
        raise ValueError("PC observations require the Windows companion.")
    try:
        data = Desktop.ps("[Console]::OutputEncoding=[Text.UTF8Encoding]::new(); " + SCRIPTS[kind])
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("Windows could not finish this observation. Try again.") from exc
    rows = data if isinstance(data, list) else [data] if isinstance(data, dict) and data else []
    rows = [row for row in rows if isinstance(row, dict) and isinstance(row.get("label"), str)]
    if kind == "target":
        query = " ".join(re.findall(r"[a-z0-9]+", target.lower()))
        rows = [row for row in rows if query and query in " ".join(re.findall(r"[a-z0-9]+", row["label"].lower()))][:5]
        rows = [{"label": row["label"][:120], "detail": f"Screen position {row.get('x', 0)}, {row.get('y', 0)}"} for row in rows]
    else:
        rows = [{key: str(row[key])[:160] for key in ("label", "detail", "time") if key in row} for row in rows]
    return {"kind": kind, "items": rows}
