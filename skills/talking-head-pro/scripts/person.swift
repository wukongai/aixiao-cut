import Foundation
import CoreVideo
import Vision

// Reads local BGRA samples in presentation order. No actor or audio is created.
let args = CommandLine.arguments
guard args.count == 4, let width = Int(args[1]), let height = Int(args[2]),
      let count = Int(args[3]), width > 0, height > 0, count > 0 else { exit(2) }
let request = VNGeneratePersonSegmentationRequest()
request.outputPixelFormat = kCVPixelFormatType_OneComponent8
request.qualityLevel = .balanced
let handler = VNSequenceRequestHandler()
let src = FileHandle.standardInput
let dst = FileHandle.standardOutput
for _ in 0..<count {
    autoreleasepool {
        let n = width*height*4
        var input = Data()
        while input.count < n {
            let block = src.readData(ofLength: n-input.count)
            if block.isEmpty { exit(3) }
            input.append(block)
        }
        var ref: CVPixelBuffer?
        guard CVPixelBufferCreate(nil,width,height,kCVPixelFormatType_32BGRA,nil,&ref) == kCVReturnSuccess,
              let pixel = ref else { exit(4) }
        CVPixelBufferLockBaseAddress(pixel,[])
        let stride = CVPixelBufferGetBytesPerRow(pixel)
        let addr = CVPixelBufferGetBaseAddress(pixel)!
        input.withUnsafeBytes { (data: UnsafeRawBufferPointer) in
            for y in 0..<height {
                memcpy(addr.advanced(by:y*stride),data.baseAddress!.advanced(by:y*width*4),width*4)
            }
        }
        CVPixelBufferUnlockBaseAddress(pixel,[])
        do { try handler.perform([request],on:pixel) }
        catch { FileHandle.standardError.write(Data("Local Vision unavailable\n".utf8)); exit(5) }
        guard let mask = request.results?.first?.pixelBuffer else { exit(6) }
        CVPixelBufferLockBaseAddress(mask,.readOnly)
        defer { CVPixelBufferUnlockBaseAddress(mask,.readOnly) }
        let w = CVPixelBufferGetWidth(mask)
        let h = CVPixelBufferGetHeight(mask)
        let rowSize = CVPixelBufferGetBytesPerRow(mask)
        let base = CVPixelBufferGetBaseAddress(mask)!
        let shape = [UInt32(w).littleEndian,UInt32(h).littleEndian]
        shape.withUnsafeBytes { dst.write(Data($0)) }
        for y in 0..<h { dst.write(Data(bytes:base.advanced(by:y*rowSize),count:w)) }
    }
}
