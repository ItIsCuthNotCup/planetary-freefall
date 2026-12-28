// Tiny Metal host for the free-fall volume integrator. Apple silicon uses unified memory.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
static id<MTLDevice> device;
static id<MTLCommandQueue> queue;
static id<MTLComputePipelineState> render;
static id<MTLTexture> planet, grs, air, cache;
static id<MTLBuffer> acc;
static id<MTLTexture> tex2(const unsigned char*p, int w,int h){
    MTLTextureDescriptor *d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:w height:h mipmapped:YES];
    d.storageMode=MTLStorageModeShared;
    id<MTLTexture> r=[device newTextureWithDescriptor:d];
    [r replaceRegion:MTLRegionMake2D(0,0,w,h) mipmapLevel:0 withBytes:p bytesPerRow:w*4];
    id<MTLCommandBuffer> c=queue.commandBuffer; id<MTLBlitCommandEncoder> b=c.blitCommandEncoder;
    [b generateMipmapsForTexture:r];[b endEncoding];[c commit];[c waitUntilCompleted];return r;
}
extern "C" int start(const char *source, unsigned char *a,int aw,int ah,unsigned char *b,int bw,int bh, unsigned char *vol, int sz){
@autoreleasepool{
    device=MTLCreateSystemDefaultDevice(); if(!device) return -1;
    queue=device.newCommandQueue;
    NSError *error=nil;
    id<MTLLibrary> lib=[device newLibraryWithSource:[NSString stringWithUTF8String:source] options:nil error:&error];
    if(!lib){NSLog(@"%@",error);return -2;}
    render=[device newComputePipelineStateWithFunction:[lib newFunctionWithName:@"atmosphere"] error:&error];
    if(!render){NSLog(@"%@",error);return -3;}
    planet=tex2(a,aw,ah);grs=tex2(b,bw,bh);
    MTLTextureDescriptor *desc=[MTLTextureDescriptor new];
    desc.textureType=MTLTextureType3D;desc.pixelFormat=MTLPixelFormatRGBA8Unorm;
    desc.width=desc.height=desc.depth=sz;
    desc.storageMode=MTLStorageModeShared;
    desc.mipmapLevelCount=1+floor(log2(sz));
    air=[device newTextureWithDescriptor:desc];
    [air replaceRegion:MTLRegionMake3D(0,0,0,sz,sz,sz) mipmapLevel:0 slice:0 withBytes:vol bytesPerRow:sz*4 bytesPerImage:sz*sz*4];
    id<MTLCommandBuffer> c=queue.commandBuffer; id<MTLBlitCommandEncoder> bl=c.blitCommandEncoder;
    [bl generateMipmapsForTexture:air];[bl endEncoding];[c commit];[c waitUntilCompleted];
    desc.width=desc.height=512;desc.depth=384;desc.mipmapLevelCount=1;
    desc.usage=MTLTextureUsageShaderRead|MTLTextureUsageShaderWrite;
    desc.pixelFormat=MTLPixelFormatRGBA16Float;
    desc.storageMode=MTLStorageModePrivate;
    cache=[device newTextureWithDescriptor:desc];
    id<MTLComputePipelineState> bake=[device newComputePipelineStateWithFunction:[lib newFunctionWithName:@"precompute"] error:&error];
    if(!bake){NSLog(@"%@",error);return -4;}
    id<MTLCommandBuffer> pres=queue.commandBuffer;
    id<MTLComputeCommandEncoder> ex=pres.computeCommandEncoder;
    [ex setComputePipelineState:bake];
    [ex setTexture:air atIndex:0];[ex setTexture:cache atIndex:1];
    [ex dispatchThreads:MTLSizeMake(desc.width,desc.height,desc.depth) threadsPerThreadgroup:MTLSizeMake(8,4,4)];
    [ex endEncoding]; [pres commit];[pres waitUntilCompleted];
    if(pres.status==MTLCommandBufferStatusError){NSLog(@"%@",pres.error);return -5;}
    return 1;
}}
extern "C" int shoot(float *params, int samples, int w, int h,float *out){
@autoreleasepool{
    if(!acc||acc.length<w*h*16)acc=[device newBufferWithLength:w*h*16 options:MTLResourceStorageModeShared];
    id<MTLCommandBuffer> c=queue.commandBuffer;
    for(int i=0;i<samples;i++){
        id<MTLComputeCommandEncoder> e=c.computeCommandEncoder;
        [e setComputePipelineState:render];
        [e setTexture:planet atIndex:0];[e setTexture:grs atIndex:1];[e setTexture:air atIndex:2];
        [e setTexture:cache atIndex:3];[e setBuffer:acc offset:0 atIndex:0];[e setBytes:params+20*i length:80 atIndex:1];
        int data[]={w,h,i,samples}; [e setBytes:data length:16 atIndex:2];
        [e dispatchThreads:MTLSizeMake(w,h,1) threadsPerThreadgroup:MTLSizeMake(16,8,1)];
        [e endEncoding];
    }
    [c commit];[c waitUntilCompleted];
    if(c.status==MTLCommandBufferStatusError){NSLog(@"%@",c.error);return -1;}
    memcpy(out,acc.contents,w*h*16);return 0;
}}
