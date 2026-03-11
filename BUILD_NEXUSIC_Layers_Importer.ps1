$runNow = $True

$name = "NEXUS_Layers_Importer"
$mainFile = "NEXUSIC_Layers_Importer.py"
$appVersion = "app_version_info.py"

$projectPath = "C:\PyProjects\Offline\ISO_Darwings"
$venvPath = "C:\PyProjects\Offline\ISO_Darwings\venv\Scripts\pyinstaller"

# Set Version Py
$set_version_py = "C:\PyProjects\Offline\ISO_Darwings\_version.py"
$pythonProgramPath = "C:\PyProjects\Offline\ISO_Darwings\venv\Scripts\python.exe"
& $pythonProgramPath $set_version_py
$pythonOutput

$speckPath = $projectPath + "/spec"
$distPath = $projectPath + "/dist"
$workPath = $projectPath + "/build"
$console = $projectPath + "\" + $mainFile
$versionFile = $projectPath + "/" + $appVersion

# copy exe files to spec location
$speckItems = @('icon.png')

if ($speckItems.Count -gt 0)
{
    if (-not (Test-Path -Path $speckPath))
    {New-Item -ItemType Directory -Path $speckPath }

    Foreach($item in $speckItems)
    {
        if ($item.Contains(".")) # swap for '\*' mehtod
        {
            $sourceItem = $projectPath + "\" + $item
            Copy-Item -Path $sourceItem -Destination $speckPath -Force
        }
        else
        {
            $sourceItem = $projectPath + "\" + $item
            Copy-Item -Path $sourceItem -Destination $speckPath -Recurse -Force -Container
        }
    }
}

$string_cmd = $venvPath +
        " --name " + '"' + $name + '"' +
        " --specpath " + '"' + $speckPath + '"' +
        " --distpath " + '"' + $distPath + '"' +
        " --workpath " + '"' + $workPath + '"' +
        " --onefile " +
        " --console " + '"' + $console + '"' +
        " --version-file " + '"' + $versionFile + '"' +
        " --add-data=" + '"' + "icon.png;." + '"'

if ($runNow)
    {
        Invoke-Expression -Command $string_cmd
        $requiredFiles = @('AppSettings.xml')

        if ($requiredFiles.Count -gt 0)
        {
            Foreach($file in $requiredFiles)
                {
                $sFile = $projectPath + "\" + $file
                Copy-Item -Path $sFile -Destination $distPath
                }
        }
    }

    else {
            write-Output $string_cmd
         }
