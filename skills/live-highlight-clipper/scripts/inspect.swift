// macOS 原生离线视觉。只返回人脸位置和画面中的文字，既不识别人名也不处理屏幕输入。
import Foundation
import Vision
import ImageIO
let folder = URL(fileURLWithPath:CommandLine.arguments[1], isDirectory: true)
let files = try FileManager.default.contentsOfDirectory(at:folder,includingPropertiesForKeys:nil).sorted{$0.path < $1.path}
func box(_ b:CGRect) -> [Double] {
    return [b.minX,1.0-b.maxY,b.width,b.height].map{round($0*1000)/1000}
}
for (k,file) in files.enumerated() where file.pathExtension == "jpg" {
    autoreleasepool {
        var record:[String:Any] = ["i":k]
        let faces = VNDetectFaceRectanglesRequest()
        let text = VNRecognizeTextRequest()
        text.recognitionLevel = .accurate
        text.recognitionLanguages = ["zh-Hans","en-US"]
        text.usesLanguageCorrection = false
        text.minimumTextHeight = 0.016
        do {
            let reader=VNImageRequestHandler(url:file,options:[:])
            if k%(files.count>1400 ? 7 : 3) == 0 {try reader.perform([faces,text])} else {try reader.perform([faces])}
            record["faces"]=(faces.results ?? []).map{box($0.boundingBox)}
            record["lines"]=(text.results ?? []).compactMap{obs -> [String:Any]? in
                guard let choice = obs.topCandidates(1).first,choice.confidence > 0.20 else{return nil}
                return ["text":choice.string,"box":box(obs.boundingBox)]
            }
        } catch {record["error"]="vision"}
        if let out=try? JSONSerialization.data(withJSONObject:record,options:[.sortedKeys]){
            print(String(data:out,encoding:.utf8)!)
        }
    }
}
