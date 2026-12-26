param(
    [Parameter(Mandatory=$true)][string]$SourceFile,
    [Parameter(Mandatory=$true)][ValidateSet("kdesk", "kdesk/apps")][string]$Destination
)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$storageType=[Windows.Devices.Portable.StorageDevice,Windows.Devices.Portable,ContentType=WindowsRuntime]
$deviceType=[Windows.Devices.Enumeration.DeviceInformation,Windows.Devices.Enumeration,ContentType=WindowsRuntime]
$deviceList=[Windows.Devices.Enumeration.DeviceInformationCollection,Windows.Devices.Enumeration,ContentType=WindowsRuntime]
$folderType=[Windows.Storage.StorageFolder,Windows.Storage,ContentType=WindowsRuntime]
$fileType=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$openTask=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Get-AsyncValue($op, $resultType) {
    $task=$openTask.MakeGenericMethod($resultType).Invoke($null,@($op))
    if (-not $task.Wait(12000)) {throw "Operation Timeout"}
    $task.GetAwaiter().GetResult()
}
$devices=Get-AsyncValue ($deviceType::FindAllAsync($storageType::GetDeviceSelector())) $deviceList
$canmv=$devices | Where-Object { $_.Id -like '*VID_1209&PID_ABD1*' }
if (@($canmv).Count -ne 1) {throw "Expected a single K230"}
$root=$storageType::FromId($canmv.Id)
$card=Get-AsyncValue ($root.GetFolderAsync('sdcard')) $folderType
$desk=Get-AsyncValue ($card.GetFolderAsync('kdesk')) $folderType
$apps=Get-AsyncValue ($desk.GetFolderAsync('apps')) $folderType

$target = if ($Destination -eq "kdesk/apps") { $apps } else { $desk }
$file = Get-AsyncValue ($fileType::GetFileFromPathAsync($SourceFile)) $fileType
$mode = [Windows.Storage.NameCollisionOption]::ReplaceExisting
if ($file.Name -eq 'deepseek.key') {
    $mode = [Windows.Storage.NameCollisionOption]::FailIfExists
}
$copied = Get-AsyncValue ($file.CopyAsync($target, $file.Name, $mode)) $fileType
if ($copied.Name -ne $file.Name) { throw 'Unexpected target name' }
