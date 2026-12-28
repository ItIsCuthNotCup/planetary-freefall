// Gaze-dependent visor pass. Static coating texture in visor space and an
// exposure-varying source pyramid sampled by the two glass surfaces.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
static id<MTLDevice> chip;
static id<MTLCommandQueue> cmds;
static id<MTLComputePipelineState> lens;
static id<MTLTexture> mask,scene;
static id<MTLBuffer> out;
static id<MTLTexture> make(int w,int h,MTLPixelFormat format,bool mip){
    MTLTextureDescriptor* desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:format width:w height:h mipmapped:mip];
    desc.storageMode=MTLStorageModeShared;
    return [chip newTextureWithDescriptor:desc];
}
extern "C" int load_lens(char* metal,unsigned char* noise,int w,int h){
@autoreleasepool{
    chip=MTLCreateSystemDefaultDevice();
    cmds=chip.newCommandQueue;
    NSError *error=nil;
    id<MTLLibrary> lib=[chip newLibraryWithSource:[NSString stringWithUTF8String:metal] options:nil error:&error];
    if(!lib){NSLog(@"%@",error);return -1;}
    lens=[chip newComputePipelineStateWithFunction:[lib newFunctionWithName:@"optics"] error:&error];
    if(!lens){NSLog(@"%@",error);return -2;}
    mask=make(w,h,MTLPixelFormatRGBA8Unorm,false);
    [mask replaceRegion:MTLRegionMake2D(0,0,w,h) mipmapLevel:0 withBytes:noise bytesPerRow:w*4];
    scene=make(w,h,MTLPixelFormatRGBA32Float,true);
    out=[chip newBufferWithLength:w*h*12 options:MTLResourceStorageModeShared];
    return 0;
}}
extern "C" int develop(float* input, float* pars,float* pixels) {
@autoreleasepool{
    int w=scene.width,h=scene.height;
    [scene replaceRegion:MTLRegionMake2D(0,0,w,h) mipmapLevel:0 withBytes:input bytesPerRow:w*16];
    id<MTLCommandBuffer> c=cmds.commandBuffer;
    id<MTLBlitCommandEncoder> bl=c.blitCommandEncoder;
    [bl generateMipmapsForTexture:scene];[bl endEncoding];
    id<MTLComputeCommandEncoder> e=c.computeCommandEncoder;
    [e setComputePipelineState:lens];
    [e setTexture:scene atIndex:0];[e setTexture:mask atIndex:1];
    [e setBuffer:out offset:0 atIndex:0];[e setBytes:pars length:64 atIndex:1];
    [e dispatchThreads:MTLSizeMake(w,h,1) threadsPerThreadgroup:MTLSizeMake(16,8,1)];
    [e endEncoding];[c commit];[c waitUntilCompleted];
    if(c.status==MTLCommandBufferStatusError){NSLog(@"%@",c.error);return -1;}
    memcpy(pixels,out.contents,w*h*12);
    return 0;
}}
