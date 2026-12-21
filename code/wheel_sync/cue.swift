import Foundation
import AVFoundation
import Darwin

// Запланировать оба сигнала в одном буфере, не меняя системную громкость.
if CommandLine.arguments.dropFirst().first == "--clock-only" {
    print(clock_gettime_nsec_np(CLOCK_UPTIME_RAW))
    exit(0)
}
guard CommandLine.arguments.count == 2 else { exit(2) }
let player = try AVAudioPlayer(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
guard player.prepareToPlay() else { exit(3) }
let clock = clock_gettime_nsec_np(CLOCK_UPTIME_RAW)
let target = player.deviceCurrentTime + 1
guard player.play(atTime: target) else { exit(4) }
print(clock + 1_000_000_000)
fflush(stdout)
Thread.sleep(forTimeInterval: 7.5)
