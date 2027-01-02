// 为视频帧生成同尺寸时序人物遮罩，只在布景报价与人物相交时使用。
import Foundation
import Vision
import CoreVideo
import ImageIO
let dir = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory:true)
let files=try FileManager.default.contentsOfDirectory(at:dir, includingPropertiesForKeys:nil).filter{$0.pathExtension=="jpg"}.sorted{$0.path<$1.path}
let sequence = VNSequenceRequestHandler()
let segment = VNGeneratePersonSegmentationRequest()
segment.qualityLevel = .balanced
segment.outputPixelFormat = kCVPixelFormatType_OneComponent8
for file in files {
    try autoreleasepool {
        guard let data=CGImageSourceCreateWithURL(file as CFURL, nil),
              let image=CGImageSourceCreateImageAtIndex(data,0,nil) else {throw NSError(domain:"Frame",code:2)}
        try sequence.perform([segment],on:image)
        guard let mask=segment.results?.first?.pixelBuffer else {throw NSError(domain:"No person mask",code:1)}
        CVPixelBufferLockBaseAddress(mask,.readOnly)
        defer {CVPixelBufferUnlockBaseAddress(mask,.readOnly)}
        let w=CVPixelBufferGetWidth(mask),h=CVPixelBufferGetHeight(mask)
        let stride=CVPixelBufferGetBytesPerRow(mask)
        let points=CVPixelBufferGetBaseAddress(mask)!.assumingMemoryBound(to:UInt8.self)
        var bytes=Data("P5\n\(w) \(h)\n255\n".utf8)
        for j in 0..<h {bytes.append(points+j*stride,count:w)}
        try bytes.write(to:file.deletingPathExtension().appendingPathExtension("pgm"),options:.withoutOverwriting)
    }
}
