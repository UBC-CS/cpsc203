import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo
    import pandas as pd
    import matplotlib.pyplot as plt

    from decimal import Decimal, ROUND_HALF_UP


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## Processing the PL Spreadsheet

    1. Adjust the activities dictionary below.
    2. Download the grade spreadsheet from PL and adjust the appropriate filename.
    3. Run the cells.
    """)


@app.cell
def _():
    # Information about the activities of the course.
    #   'marker' should be two characters if you are doing auto_extract;
    #   otherwise it should probably be the actual column name. 
    activities = { 'class_activity': {'marker': 'CA', 
                                      'weight': 0.0, 
                                      'auto_extract': True,
                                      'aggregate': None}, 
                   'practice_exam': {'marker': 'PE', 
                                     'weight': 0.0, 
                                     'auto_extract': True,
                                     'aggregate': None},
                   'examlet': {'marker': 'EX', 
                               'weight': 0.5, 
                               'auto_extract': True,
                               'aggregate': 'drop_lowest'},
                   'lab': {'marker': 'La', 
                           'weight': 0.05, 
                           'auto_extract': True,
                           'aggregate': 'mean'},
                   'POTW': {'marker': 'PO', 
                            'weight': 0.1, 
                            'auto_extract': True,
                            'aggregate': 'mean'},
                   'project': {'marker': 'Pr', 
                               'weight': 0.09, 
                               'auto_extract': True,
                               'aggregate': 'mean'},
                   'final_exam': {'marker': 'EX6', 
                                  'weight': 0.26, 
                                  'auto_extract': False,
                                  'aggregate': 'mean'}
                 }

    # Check that weights sum to 1.
    _sum = 0
    for _ad in activities.values():
        _sum += _ad['weight']
    assert(_sum == 1.0)
    return (activities,)


@app.cell
def _():
    # Get the final version of the spreadsheet downloaded from PL.
    df_raw = pd.read_csv('CPSC_203_2026W1_2026-12-23.csv')
    df_raw
    return (df_raw,)


@app.cell
def _(df_raw):
    # Remove rows and columns that we know are irrelevant a-priori.

    # Extract only the rows which contain students who were still enrolled.
    df_stripped = df_raw[(df_raw['Role'] == 'Student')  & (df_raw['Enrollment'] == 'joined')]

    # Remove the 'Labels' column because it is irrelevant (and the first two characters match 'Lab').
    df_stripped = df_stripped.drop(columns=['Labels'])
    return (df_stripped,)


@app.cell
def _(activities, df_stripped):
    # Extract lists of column names corresponding to each type of activity.
    all_column_names = df_stripped.columns.tolist()
    for _ad in activities.values():
        if _ad['auto_extract']:
            _ad['column_names'] = [n for n in all_column_names if n[0:2] == _ad['marker']]

    # Special case for final exam.
    activities['examlet']['column_names'].remove(activities['final_exam']['marker'])
    activities['final_exam']['column_names'] = [activities['final_exam']['marker']]


@app.cell
def _(activities, df_stripped):
    # Drop columns which have no weight, since they often contain NaNs that we don't want to count.
    df = df_stripped
    for _ad in activities.values():
        if _ad['weight'] == 0.0:
            df = df.drop(columns=_ad['column_names'])

    # How many NaNs in columns which count toward the final grade?
    df['nan_count'] = df.isna().sum(axis=1)

    # Drop those rows with too many NaNs -- those students must have dropped the course.
    df = df[df['nan_count'] < 15]

    # Flag students who did not write the final exam.
    # Do it now before we convert the NaNs to zeros.
    df['DNW'] = df[activities['final_exam']['column_names']].isna()
    # We'll also make a DNW string column to use when filling in the grade spreadsheet below.
    df['DNW_string'] = pd.Series(dtype='string')
    df.loc[df['DNW'],'DNW_string'] = 'DNW'

    # Convert remaining (numeric) NaNs to zeros so that arithmetic computations work.
    numeric_columns = df.select_dtypes(include="number").columns
    df[numeric_columns] = df[numeric_columns].fillna(0)
    return (df,)


@app.cell
def _(activities, df):
    # Perform aggregations.
    for _a, _ad in activities.items():
        match _ad['aggregate']:
            case 'mean':
                df[_a] = df[_ad['column_names']].mean(axis = 1)

            case 'drop_lowest':
                df_column_set = df[_ad['column_names']]
                sum = df_column_set.sum(axis = 1)
                min = df_column_set.min(axis = 1)
                count = len(_ad['column_names'])
                df[_a] = (sum - min) / (count - 1)

            case None:
                pass

            case _:
                # Make sure there are no surprises.
                assert False


@app.cell
def _(activities, df):
    # Identify students who did not satisfy the passing criteria.
    #
    # The criteria were:
    # - At least 50% on the labs.
    # - At least 50% on the examlet + final.
    # - At least 40% on the final.

    df['failed_labs'] = df['lab'] < 50
    df['failed_exams'] = df[activities['examlet']['column_names'] 
                            + activities['final_exam']['column_names']].mean(axis=1) < 50
    df['failed_final'] = (df['final_exam'] < 40)

    print('Here are the students who did not satisfy the passing criteria.')
    print('You may want to add code to set their grade to 45%.\n')
    print(df[df['failed_final'] | df['failed_exams'] | df['failed_labs']])

    # Check that the failed students also did not write the final.
    if (df['DNW'] != (df['failed_final'] | df['failed_exams'] | df['failed_labs'])).any():
        print('\n\nWARNING: Some students who wrote the final exam are showing as failed!!\n')
        print(df[df['DNW'] != (df['failed_final'] | df['failed_exams'] | df['failed_labs'])])


@app.cell
def _(activities, df):
    # Compute final grade.
    _weights = { a: ad['weight'] for a, ad in activities.items() if ad['weight'] > 0.0 }

    # Compute final percentage in floating point.
    df['final_percentage_raw'] = df[list(_weights.keys())].mul(pd.Series(_weights)).sum(axis=1)

    # Convert to integer percentage for upload.
    # Need complicated formula so that values of 0.5 will always round up.
    df['final_percentage'] = df['final_percentage_raw'].apply(
        lambda x: int(Decimal(str(x)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    )

    df['final_letter_grade'] = df['final_percentage'].apply(letter_grade)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## Analyzing the Grading Results

    Compare with results at UBC Grades: [CPSC 203 2025W2](https://ubcgrades.com/#UBCV-2025W-CPSC-203-201), [CPSC 203 2025W1](https://ubcgrades.com/#UBCV-2025W-CPSC-203-101), [CPSC 203 2024W2](https://ubcgrades.com/#UBCV-2024W-CPSC-203-201) (or similar).

    Access to grading data through UBC PAIR seems to have disappeared...
    """)


@app.cell
def _(df):
    # Compute grade distribution statistics.
    print(df['final_percentage'].describe())
    #print(f'mean: {df['final_percentage_raw'].mean(axis=0):5.2f}')

    # Compare with results at https://ubcgrades.com/#UBCV-2025W-CPSC-203-201 (or similar).
    # Averages: 2024W2: 90.7, 2025W1: 88.4, 2025W2: 93.6


@app.cell
def _(df):
    # Visualize the grade distribution.
    grade_order = ['F', 'D', 'C-', 'C', 'C+', 'B-', 'B', 'B+', 'A-', 'A', 'A+']
    df['final_letter_grade'].value_counts().reindex(grade_order, fill_value=0).plot(kind='bar', rot=0)


@app.cell
def _(df):
    df['final_percentage'].plot.hist(bins=df['final_percentage'].nunique())


@app.cell
def _(df):
    # Use this line to extract individual student's grades for manual checking.
    df.loc[df['Name']=='??',['UID','Student Id','Name','final_percentage','final_letter_grade']]


@app.cell
def _(df):
    df


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## Uploading Final Grades

    While PL uses CWL to identify students, Workday uses student number.  In order to upload final grades, we need to create a mapping.

    1. Log in to `remote.cs.ubc.ca`.
    2. Use `classlist --rawcsv 203` to extract the mapping data.  If necessary, include flag `-p YYYYWN` to specify a term other than the current term.  Note that the regular `classlist` data won't show the student's CWL (actually their CWL-based email address) if they have not run `getacct`, but the raw database includes separate column(s) for student (and employee) bare CWL whether or not they have run `getacct`.
    3. Copy the resulting CSV into the grading directory and adjust the corresponding filename below appropriately.
    4. Run the cell below which fills in the CWL to student number mapping.
    5. Download a grading spreadsheet (`.xlsx` format) by clicking the *download icon* ⤓ from Workday's *Final Grade Submission Tool* (FGST) -- which is hidden in the teaching menu -- and adjust the corresponding filename below appropriately.
    6. Run the cells below which fill in and overwrite the grading spreadsheet.  Possibly check the overwritten grading spreadsheet to make sure it actually contains grades and there aren't any duplicated rows at the bottom.
    7. Upload the updated grading spreadsheet in the FGST (fingers crossed):
       - Click *upload grades* and drop the spreadsheet file as specified.
       - Click *validate*.  May see warnings about students who have already withdrawn.
       - Manually validate any DNWs, any failing grades, and a random selection of other grades.  There is a cell above already written for extracting the details of individual students by name.
       - Click *save*.
       - Click *proceed for submission*.
    """)


@app.cell
def _(df):
    # Load the mapping spreadsheet.
    df_mapping = pd.read_csv('classlist-raw-2026W1.csv')

    # There is one row for each registration type.  Keep only the lecture rows.
    df_mapping = df_mapping[df_mapping['instructionalFormat'] == 'Lecture']

    # Create column which adds `@ubc.ca` to CWLs.
    df_mapping['UID'] = df_mapping['stud_cwlid'] + '@ubc.ca'

    # Add column to our grade dataframe with student numbers.
    df['Student Id'] = df['UID'].map(df_mapping.set_index('UID')['stud_no'])

    # Make sure that everybody was successfully mapped.
    df_unmapped_students = df['Student Id'].isna()
    if df_unmapped_students.any():
        print(df[df_unmapped_students])
    else:
        print('All CWLs were mapped to a student number')


@app.cell
def _(df):
    # Load the FGST spreadsheet for grading.
    fgst_filename = 'AARS CourseRegistration - 2026-12-24_1702.xlsx'

    # What row does the data table start (using Python 0-based indexing)?
    # We will keep all the earlier rows unchanged.
    table_start_row = 4 - 1

    # Load the FGST spreadsheet.
    df_fgst = pd.read_excel(fgst_filename, header=table_start_row)

    # Extract those rows where a grade / status has been submitted.
    # The steps below will overwrite the grade in these rows with NaN.
    # Upon upload and validation, FGST will complain about these rows but appears to then ignore them.
    # Therefore, I am not bothering to fix the NaN in these rows.
    # Note that if we filtered these rows out of the table, then we would have too few rows when we go to overwrite
    # the table in the FGST excel file in the next cell.
    df_submitted = df_fgst.loc[df_fgst['Status'] == 'SUBMITTED'].copy()

    # Fill in the Grade column.
    df_fgst['Grade'] = df_fgst['Student Id'].map(df.set_index('Student Id')['final_percentage'])

    # Fill in the Grade Note column for the DNWs.
    df_fgst['Grade Note'] = df_fgst['Student Id'].map(df.set_index('Student Id')['DNW_string'])

    df_fgst
    return df_fgst, fgst_filename, table_start_row


@app.cell
def _(df_fgst, fgst_filename, table_start_row):
    # Save the result back to the same file by over-writing the rows in the table.
    # That will keep any rows above the table header row.
    # (It will also keep any rows below the re-written table, but since we did not filter any rows
    #  the total row count should not have changed.  Good idea to manually confirm.)
    #
    # Code from Google's AI.
    with pd.ExcelWriter(
        fgst_filename,
        mode="a",
        engine="openpyxl",
        if_sheet_exists="overlay"
    ) as writer:
        df_fgst.to_excel(
            writer,
            sheet_name="Sheet 1",
            startrow=table_start_row,  # Places the DataFrame header on Excel row table_start_row+1.
            index=False  # Do not add an extra column with DataFrame's row numbers.
        )

    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    ## Compare with Excel-based Grade Calculations

    If a separate Excel spreadsheet was constructed, here is some code to check for inconsistencies between the two calculations.
    """)


@app.cell
def _(df):
    # Compare with grades as calculated in Excel.
    df_excel = pd.read_excel('CPSC_203_2026W1-2026-12-22.xlsx', header=1)

    # Drop the rows which don't have a UID.
    df_excel = df_excel.dropna(subset=['UID'])

    # Thank you Claude...
    merged = df[['UID', 'Name', 'final_percentage']].merge(df_excel[['UID','Final grade']], on='UID', how='inner')

    differs = merged['final_percentage'].ne(merged['Final grade'])
    if differs.any():
        print(merged[differs])
    else:
        print('All grades were the same.')


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    ## Helper Functions
    """)


@app.function
# Thank you Claude...
def letter_grade(percentage: float) -> str:
    """Return the UBC letter grade for a percentage from 0 to 100."""
    if not 0 <= percentage <= 100:
        raise ValueError("percentage must be between 0 and 100")

    cutoffs = [
        (90, "A+"),
        (85, "A"),
        (80, "A-"),
        (76, "B+"),
        (72, "B"),
        (68, "B-"),
        (64, "C+"),
        (60, "C"),
        (55, "C-"),
        (50, "D"),
    ]

    for minimum, grade in cutoffs:
        if percentage >= minimum:
            return grade

    return "F"


if __name__ == "__main__":
    app.run()
