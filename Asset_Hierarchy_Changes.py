import datetime, os, json
import pandas as pd
from pynexusic import NEXUSIC_RESTAPI as NX

########################################################################################################################
def rename_assets(filePath, NX_REST):
    # Reading File Index.xlsx
    fileDF = pd.read_excel(filePath)

    for excel_index, excel_row in fileDF.iterrows():
        print('Processing ' + str(excel_index + 1) + '...')

        x_filter = {"operator": "and",
                    "where": [{"field": "View_Node.VN_ID", "value": int(excel_row['VN_ID'])}]
                    }

        x_filter = json.dumps(x_filter)

        result, result_code = NX_REST.getTable('View_Node', xFilter=x_filter, pageSize=None,
                                               current_attempt=1, verbose=False)

        for record_index, record in enumerate(result['rows']):
            comp_id = record['Component_ID']

            comp_x_filter = {"operator": "and",
                        "where": [{"field": "Component_ID", "value": int(comp_id)}]
                        }
            comp_x_filter = json.dumps(comp_x_filter)
            comp_result, comp_result_code = NX_REST.getTable('Component',
                                                             xFilter=comp_x_filter, pageSize=None,
                                                             current_attempt=1, verbose=False)

            for comp_record_index, comp_result in enumerate(comp_result['rows']):
                if excel_row['Asset'] == comp_result['Name']:
                    update_body = {'Name': excel_row['New Name']}
                    update_result, update_result_code = NX_REST.execUpdate('Component',
                                                                           str(comp_id),
                                                                           update_body)

########################################################################################################################
def delete_assets(filePath, NX_REST):
    # Reading File Index.xlsx
    fileDF = pd.read_excel(filePath)

    for excel_index, excel_row in fileDF.iterrows():
        print('Processing ' + str(excel_index + 1) + '...')

        x_filter = {"operator": "and",
                    "where": [{"field": "View_Node.VN_ID", "value": int(excel_row['VN_ID'])}]
                    }

        x_filter = json.dumps(x_filter)

        result, result_code = NX_REST.getTable('View_Node', xFilter=x_filter, pageSize=None,
                                               current_attempt=1, verbose=False)

        for record_index, record in enumerate(result['rows']):
            comp_id = record['Component_ID']

            if excel_row['Full Location'] != record['Full_Location']:
                print(str(excel_row['Full Location']) + ' was not found in the database')

            # Delete Asset from View_Node
            del_resp, del_status = NX_REST.deleteRecord('View_Node',
                                                        record['VN_ID'],
                                                        verbose=False)

            if del_status == 204:
                print('Deleted records from ' + 'View_Node' + ' : ' +
                      str(record_index + 1) + ' of ' + str(len(result['rows'])) + '...')
            else:
                print('Delete error ' + 'View_Node' + ' : ' +
                      str(record_index + 1) + ' of ' + str(len(result['rows'])) + '...' +
                      del_resp)

            # Delete Asset from Component
            del_resp, del_status = NX_REST.deleteRecord('Component',
                                                        comp_id,
                                                        verbose=False)

            if del_status == 204:
                print('Deleted records from ' + 'Component' + ' : ' +
                      str(record_index + 1) + ' of ' + str(len(result['rows'])) + '...')
            else:
                print('Delete error ' + 'Component' + ' : ' +
                      str(record_index + 1) + ' of ' + str(len(result['rows'])) + '...' +
                      del_resp)

########################################################################################################################
def get_assets(comp_name, NX_REST):
    x_filter = {"operator": "and",
                "where": [{"field": "Component.Name", "value": comp_name}]
                }

    x_filter = json.dumps(x_filter)

    result, result_code = NX_REST.getTable('Component', xFilter=x_filter, pageSize=None,
                                           current_attempt=1, verbose=False)

    for record_index, record in enumerate(result['rows']):
        print('')

########################################################################################################################
if __name__ == "__main__":
    ############################################################################################
    # User Inputs
    ############################################################################################
    filePath = r'CMLs with forward slashes.xlsx'
    nexus_baseURI = ''
    nexus_username = ''
    nexus_password = ''

    ############################################################################################
    # Script logic starts here
    ############################################################################################
    scr_StartTime = datetime.datetime.now()

    NX_REST = NX.NEXUSIC_REST(nexus_baseURI, authentication_type='APIKEY', api_key=nexus_password, max_attempts=2,
                              verbose=True)

    NX_REST.verbose = False
    print('IC-Web URL: ' + NX_REST.icweb_uri)

    # delete_assets(filePath, NX_REST)
    # get_assets('FL-HV-217053', NX_REST)
    rename_assets(filePath, NX_REST)

    ############################################################################################
    scr_EndTime = datetime.datetime.now()
    elapsedTime = scr_EndTime - scr_StartTime
    print('Data processing completed.....runtime: %s' % (str(elapsedTime)))
