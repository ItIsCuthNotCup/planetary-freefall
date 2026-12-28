"""Save 16-bit frames directly from the uncompressed RGB intermediate."""
import numpy as np
from pathlib import Path
import cv2
for frame,name in ((47,'First light'),(447,'Inside the storm')):
    data=np.fromfile(f'build/final/{frame:04}.rgb',dtype='<u2').reshape(1080,1920,3)
    assert cv2.imwrite('review/'+name+'.png',data[:,:,::-1])
