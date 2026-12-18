"""Host C++ tests. No serial access, devices, Arduino SDK or downloaded libraries."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os,sys,subprocess
HERE=Path(__file__).resolve().parent
HW=HERE.parent/'hardware/ConradField'
def run():
    with TemporaryDirectory(prefix='conrad-test-') as temp:
        base=Path(temp)
        for name in ['Arduino.h','Wire.h','esp_lcd_panel_rgb.h','esp_lcd_panel_ops.h','esp_heap_caps.h','Preferences.h','freertos/FreeRTOS.h','freertos/task.h','freertos/queue.h']:
            p=base/name
            p.parent.mkdir(exist_ok=True)
            p.write_text('#pragma once\n#include "mock_hal.h"\n')
        for target in ['probe','screen','board']:
            flags=['-std=c++17','-Wall','-Wextra','-Os','-DFIELD_LAYOUT_TEST','-I'+str(HW),'-I'+str(HERE),'-I'+str(base)]
            if '--sanitize' in sys.argv:flags+=['-fsanitize=address,undefined','-fno-sanitize-recover=all']
            exe=base/target
            subprocess.run([os.getenv('CXX','c++'),*flags,HERE/(target+'.cpp'),HW/'Weights.cpp',HW/'Sites.cpp',HW/'Type.cpp','-o',exe],check=True)
            args=[exe]
            if target=='screen' and os.getenv('RENDER'):args.append(os.environ['RENDER'])
            result=subprocess.run(args,capture_output=True)
            print(result.stdout.decode().strip(),flush=True)
            if result.stderr:raise RuntimeError(result.stderr.decode()[:2000])
            result.check_returncode()
if __name__=='__main__':run()
