' 免安装启动器：无控制台窗口，自动寻找可用的 Python 3
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
script = here & "\weather_bar.py"

py = ""
localPy = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python\Python314\pythonw.exe"
If fso.FileExists(localPy) Then
    py = localPy
ElseIf fso.FileExists("C:\Python314\pythonw.exe") Then
    py = "C:\Python314\pythonw.exe"
End If

If py = "" Then
    py = "pyw.exe -3"
End If

sh.Run """" & py & """ """ & script & """", 0, False
