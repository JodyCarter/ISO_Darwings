import os
import datetime
import pandas as pd

########################################################################################################################
def progressBar(name, value, endvalue, bar_length=50, width=20):
    percent = float(value) / endvalue
    arrow = '-' * int(round(percent * bar_length) - 1) + '>'
    spaces = ' ' * (bar_length - len(arrow))
    print("\r{0: <{1}} : [{2}]{3}%    ".format(name, width, arrow + spaces, int(round(percent * 100))), end='')

########################################################################################################################
def rename_pdfs(rootFolder):
    for current_dir, subdirs, files in os.walk(rootFolder):
        for i in range(0, len(files)):
            # Progress bar
            msg = 'Counting files: ' + files[i]
            progressBar(msg, i + 1, len(files), bar_length=20, width=10)

            if not files[i].endswith('.pdf'):
                continue

            src = os.path.join(current_dir, files[i])
            dst = os.path.join(current_dir, files[i].replace('-Model',''))
            os.rename(src, dst)

########################################################################################################################
def create_library_import_file(rootFolder):
    recordsList = []
    for current_dir, subdirs, files in os.walk(rootFolder):
        for i in range(0, len(files)):
            # Progress bar
            msg = 'Counting files: ' + files[i]
            progressBar(msg, i + 1, len(files), bar_length=20, width=10)

            if not files[i].endswith('.pdf'):
                continue

            src = os.path.join(current_dir, files[i])

            record = {'Library type.Name': 'Inspection Drawings',
                      'Library.Name': files[i],
                      'Library.Attachment': src,
                      'Library.Use in Reports': 'Yes',
                      'Library.Show Grey Scale': 'No',
                      'Library.Show Captions': 'Yes',
                      'Library.Show Dimensions': 'Yes'}
            recordsList.append(record)

    result_df = pd.DataFrame(recordsList)
    outputPath = os.path.join(rootFolder, 'Library Import Sheet.xlsx')
    result_df.to_excel(outputPath, index=False)

########################################################################################################################
def create_autocad_script(rootFolder):
    result = open('batch.scr', 'w')
    for current_dir, subdirs, files in os.walk(rootFolder):
        for i in range(0, len(files)):
            # Progress bar
            msg = 'Counting files: ' + files[i]
            progressBar(msg, i + 1, len(files), bar_length=20, width=10)

            if not files[i].endswith('.dwg'):
                continue

            filename = os.path.join(current_dir, files[i])
            result.write('_open "' + filename + '"' + '\n')
            result.write('_zoom extents' + '\n')
            result.write('_qsave' + '\n')
            result.write('_close' + '\n')

    result.close()

########################################################################################################################
if __name__ == "__main__":
    ############################################################################################
    # User Inputs
    ############################################################################################
    rootFolder = r'U:\Raw\TRAIN 3 FINAL AUTOCAD DRAWINGS AFTER REVIEW - INCLUDING REVISED DWGs\TRAIN 3 New PDF\PIPING'
    # rootFolder = r'U:\Raw\TRAIN 4  AUTOCAD DRAWINGS AFTER REVIEW\TRAIN 4 AUTOCAD\PIPING'

    ############################################################################################
    # Script logic starts here
    ############################################################################################
    scr_StartTime = datetime.datetime.now()

    # create_autocad_script(rootFolder)
    rename_pdfs(rootFolder)
    # create_library_import_file(rootFolder)

    ############################################################################################
    scr_EndTime = datetime.datetime.now()
    elapsedTime = scr_EndTime - scr_StartTime
    print('Data processing completed.....runtime: %s' % (str(elapsedTime)))
