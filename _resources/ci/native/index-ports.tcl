if {[llength $argv] != 4} {error "Usage: index-ports.tcl INDEX EXPECTED PORTS MISSING"}
lassign $argv index expected output missing
set channel [open $expected r]
set selected [dict create]
foreach directory [split [string trim [read $channel]] \n] {
    dict set selected $directory 0
}
close $channel
set channel [open $index r]
fconfigure $channel -encoding utf-8 -translation lf
set ports [dict create]
while {[gets $channel header] >= 0} {
    if {[llength $header] != 2} {error "Malformed PortIndex header"}
    lassign $header name length
    if {![string is integer -strict $length] || $length < 1} {error "Invalid index length"}
    set record [read $channel $length]
    if {[string length $record] != $length} {error "Truncated PortIndex record"}
    if {![regexp {^[A-Za-z0-9][A-Za-z0-9_.+-]*$} $name]} {error "Unsafe port name: $name"}
    set directory [dict get $record portdir]
    if {![dict exists $selected $directory]} {continue}
    if {[dict exists $ports $name]} {error "Duplicate indexed port: $name"}
    dict set ports $name $directory
    dict set selected $directory 1
}
close $channel
set channel [open $output w]
foreach name [lsort [dict keys $ports]] {
    puts $channel "$name\t[dict get $ports $name]"
}
close $channel
set channel [open $missing w]
dict for {directory found} $selected {
    if {!$found} {puts $channel $directory}
}
close $channel
