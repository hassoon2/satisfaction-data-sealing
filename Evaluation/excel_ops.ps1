# The five harmless operations of Table 9, done by Microsoft Excel itself through its COM interface.
# Each operation starts from a fresh copy of the sealed file. Excel works on copies in the local
# temporary folder (outside cloud sync); the results are copied to stageN\excel\.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$work = Join-Path $env:TEMP "sealing-evaluation\excel"
New-Item -ItemType Directory -Force $work | Out-Null

$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false
$xl.DisplayAlerts = $false
try {
    foreach ($n in 1, 2, 3) {
        $src = Join-Path $here "stage$n\data.xlsx"
        $out = Join-Path $here "stage$n\excel"
        New-Item -ItemType Directory -Force $out | Out-Null
        $ops = [ordered]@{
            "op1-open-save.xlsx"        = { param($wb, $ws) $wb.Save() }
            "op2-csv-utf8.csv"          = { param($wb, $ws, $dst) $wb.SaveAs($dst, 62) }     # 62 = CSV UTF-8
            "op3-reorder-columns.xlsx"  = { param($wb, $ws)
                [void]$ws.Columns.Item(5).Cut()                                         # the last service (column E)
                [void]$ws.Columns.Item(2).Insert()                                      # moved before the time
                $wb.Save() }
            "op4-sort-rows.xlsx"        = { param($wb, $ws)
                $rows = $ws.UsedRange.Rows.Count
                $ws.Sort.SortFields.Clear()
                [void]$ws.Sort.SortFields.Add($ws.Range("C2:C$rows"), 0, 2)              # first service, descending
                $ws.Sort.SetRange($ws.UsedRange)
                $ws.Sort.Header = 1
                $ws.Sort.Apply()
                $wb.Save() }
            "op5-number-format.xlsx"    = { param($wb, $ws)
                $ws.Range("C:E").NumberFormat = "0.00"                                  # the three answers
                $ws.Range("B:B").NumberFormat = "dd/mm/yyyy hh:mm:ss"                   # the submission time
                $wb.Save() }
        }
        foreach ($name in $ops.Keys) {
            $copy = Join-Path $work "stage$n-$([IO.Path]::GetFileNameWithoutExtension($name)).xlsx"
            Copy-Item $src $copy -Force
            $wb = $xl.Workbooks.Open($copy)
            $ws = $wb.Worksheets.Item(1)
            $dst = Join-Path $work "stage$n-$name"
            & $ops[$name] $wb $ws $dst
            $wb.Close($false)
            $result = if ($name.EndsWith(".csv")) { $dst } else { $copy }
            Copy-Item $result (Join-Path $out $name) -Force
            "stage $n  $name  done"
        }
    }
}
finally {
    $xl.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl)
    [GC]::Collect()
}
