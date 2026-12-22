package require macports
set expected [file normalize [lindex $argv 0]]
mportinit
if {[file normalize $macports::prefix] ne $expected} {error "MacPorts prefix mismatch"}
set registry [file normalize ${macports::registry.path}]
if {![string match "$expected/*" $registry]} {error "Registry is outside the isolated prefix"}
puts "prefix=$macports::prefix"
puts "registry=$registry"
puts "build_arch=$macports::build_arch"
