' 免安装启动器：无控制台窗口，逐项探测可用的 Python 3
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
script = here & "\weather_bar.py"

py = ""
localPy = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python\Python314\pythonw.exe"
If fso.FileExists(localPy) Then
    py = localPy
Else
    candidates = Array( _
        sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python\Python313\pythonw.exe", _
        sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python\Python312\pythonw.exe", _
        sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python\Python311\pythonw.exe", _
        sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python\Python310\pythonw.exe", _
        "C:\Python314\pythonw.exe", _
        "C:\Python313\pythonw.exe", _
        "C:\Python312\pythonw.exe", _
        "C:\Python311\pythonw.exe", _
        "C:\Python310\pythonw.exe")
    For Each c In candidates
        If fso.FileExists(c) Then
            py = c
            Exit For
        End If
    Next
End If

If py <> "" Then
    sh.Run """" & py & """ """ & script & """", 0, False
Else
    ' pyw.exe -3 是两个参数，不能整体加引号
    sh.Run "pyw.exe -3 """ & script & """", 0, False
End If
