# UV-5R Mini update-mode ping test (read-only)
# Sends ONLY the flasher's "ping" frame (AA 55 01 00 06 42 F2) and shows what the radio sends back.
# Nothing is written to the radio. It runs the test twice:
#   Test A: DTR/RTS OFF  (what the Open-UV5R-Mini web flasher does)
#   Test B: DTR/RTS ON   (what CHIRP and the project's Python flasher do)

$ports = [System.IO.Ports.SerialPort]::GetPortNames()
Write-Host "Serial ports found: $($ports -join ', ')"
$com = Read-Host "Type the CP210x port name (for example COM5)"

$ping = [byte[]](0xAA,0x55,0x01,0x00,0x06,0x42,0xF2)
$want = "AA-55-01-00-01-A5-82"

function Run-Test($label, $signals) {
    Write-Host ""
    Write-Host "=== $label ===" -ForegroundColor Cyan
    Write-Host "Switch the radio OFF now. Press Enter, then within 30 seconds hold PTT-B + = and switch it on."
    Read-Host | Out-Null
    $p = New-Object System.IO.Ports.SerialPort $com, 9600, ([System.IO.Ports.Parity]::None), 8, ([System.IO.Ports.StopBits]::One)
    $p.DtrEnable = $signals
    $p.RtsEnable = $signals
    $p.ReadTimeout = 100
    try { $p.Open() } catch { Write-Host "Could not open $com : $($_.Exception.Message)" -ForegroundColor Red; return "port error" }
    $all = New-Object System.Collections.Generic.List[byte]
    $end = (Get-Date).AddSeconds(30)
    $result = "NO ANSWER"
    while ((Get-Date) -lt $end) {
        $p.Write($ping, 0, $ping.Length)
        $t = (Get-Date).AddSeconds(1)
        while ((Get-Date) -lt $t) {
            if ($p.BytesToRead -gt 0) {
                $buf = New-Object byte[] $p.BytesToRead
                $n = $p.Read($buf, 0, $buf.Length)
                $all.AddRange([byte[]]$buf[0..($n-1)])
                Write-Host ("  received: " + [BitConverter]::ToString($buf, 0, $n))
            }
            Start-Sleep -Milliseconds 50
        }
        if ($all.Count -gt 0 -and ([BitConverter]::ToString($all.ToArray())).Contains($want)) { $result = "RADIO ANSWERED"; break }
        Write-Host -NoNewline "."
    }
    $p.Close()
    Write-Host ""
    if ($result -eq "RADIO ANSWERED") { Write-Host "$label : RADIO ANSWERED the ping" -ForegroundColor Green }
    elseif ($all.Count -gt 0) { $result = "BYTES BUT NO VALID ANSWER"; Write-Host "$label : got bytes, but not the expected answer" -ForegroundColor Yellow }
    else { Write-Host "$label : nothing came back" -ForegroundColor Red }
    return $result
}

$a = Run-Test "Test A (DTR/RTS OFF, like the web flasher)" $false
$b = Run-Test "Test B (DTR/RTS ON, like CHIRP)" $true

Write-Host ""
Write-Host "RESULTS" -ForegroundColor Cyan
Write-Host "  Test A (DTR/RTS OFF): $a"
Write-Host "  Test B (DTR/RTS ON):  $b"
Write-Host "Switch the radio off and on normally (no keys held) when you're done."
