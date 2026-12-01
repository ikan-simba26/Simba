# Opens the raw report in Word (hidden), updates the table of contents and every field,
# saves the final .docx and exports a PDF. Only the Word process this script started is stopped.
param([string]$Dir = "D:\simba\.scratch\report\out")
$raw = Join-Path $Dir "SIMBA_FYP_Report_raw.docx"
$final = Join-Path $Dir "SIMBA_FYP_Report.docx"
$pdf = Join-Path $Dir "SIMBA_FYP_Report.pdf"
$before = @(Get-Process -Name WINWORD -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
$word = New-Object -ComObject Word.Application
$mine = @(Get-Process -Name WINWORD -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.Id } | ForEach-Object { $_.Id })
"word pids started: $($mine -join ',')"
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $doc = $word.Documents.Open($raw, $false, $false, $false)
    for ($k = 0; $k -lt 2; $k++) {
        foreach ($t in $doc.TablesOfContents) { $t.Update() }
        $null = $doc.Fields.Update()
        $doc.Repaginate()
    }
    $doc.SaveAs2($final, 16)
    $doc.ExportAsFixedFormat($pdf, 17)
    "pages: " + $doc.ComputeStatistics(2)
    $doc.Close($false)
} finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    Start-Sleep -Seconds 2
    foreach ($id in $mine) { if (Get-Process -Id $id -ErrorAction SilentlyContinue) { Stop-Process -Id $id -Force } }
}
