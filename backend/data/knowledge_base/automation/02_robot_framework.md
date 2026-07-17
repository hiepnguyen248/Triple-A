# Robot Framework — Test Automation

## 1. Robot Framework Basics

```bash
pip install robotframework robotframework-seleniumlibrary
```

### File Structure
```
*** Settings ***
Documentation    Suite description here
Library          Collections
Library          String
Library          SeleniumLibrary
Resource         ../resources/common.resource
Suite Setup      Open Browser    http://localhost:3000    chrome
Suite Teardown   Close Browser

*** Variables ***
${BASE_URL}      http://localhost:3000
${TIMEOUT}       10s
${BROWSER}       chrome

*** Test Cases ***
Test Page Title
    [Documentation]    Verify the page title is correct
    [Tags]             smoke    ui
    Title Should Be    Python Learning Hub

Test Navigation To Learn Tab
    [Documentation]    Verify navigation to Learn tab works
    [Tags]             navigation    smoke
    Click Element      id:nav-learn
    Wait Until Element Is Visible    id:learn-page    ${TIMEOUT}
    Page Should Contain    Learning Topics

*** Keywords ***
Navigate To Tab
    [Arguments]    ${tab_name}
    [Documentation]    Click a navigation tab and wait for page to load
    Click Element    id:nav-${tab_name}
    Wait Until Element Is Visible    id:${tab_name}-page    ${TIMEOUT}
```

---

## 2. Keywords (Custom & Library)

```robot
*** Settings ***
Library    Collections
Library    String
Library    OperatingSystem

*** Keywords ***

# Keyword with arguments
Create Test User
    [Arguments]    ${username}    ${email}    ${role}=learner
    [Documentation]    Create a user and return the user dict
    ${user}=    Create Dictionary
    ...         username=${username}
    ...         email=${email}
    ...         role=${role}
    [Return]    ${user}

# Keyword with setup/teardown
Login As User
    [Arguments]    ${username}    ${password}
    [Setup]    Clear Browser Cookies
    Go To    ${BASE_URL}/login
    Input Text    id:username    ${username}
    Input Text    id:password    ${password}
    Click Button    id:login-btn
    Wait Until Element Is Visible    id:dashboard    10s
    [Teardown]    Log    Logged in as ${username}

# Keyword with FOR loop
Verify All Topics Present
    [Documentation]    Check all 6 learning topics are displayed
    @{TOPICS}=    Create List    DSA    OOP    Database    LLM & AI    Web    Automation
    FOR    ${topic}    IN    @{TOPICS}
        Page Should Contain    ${topic}
    END

# Keyword with IF
Select Topic Based On Level
    [Arguments]    ${level}
    IF    '${level}' == 'beginner'
        Click Element    id:topic-oop
    ELSE IF    '${level}' == 'intermediate'
        Click Element    id:topic-dsa
    ELSE
        Click Element    id:topic-llm_ai
    END

# Error handling
Try To Click Element
    [Arguments]    ${locator}
    TRY
        Click Element    ${locator}
        Log    Successfully clicked ${locator}
    EXCEPT    ElementNotFound    type=GLOB
        Log    Element ${locator} not found, skipping    WARN
    END
```

---

## 3. Variables & Data Types

```robot
*** Variables ***
# Scalar
${NAME}          Alice
${TIMEOUT}       30s
${BASE_URL}      http://localhost:8000

# List
@{TOPICS}        dsa    oop    database    llm_ai    web    automation

# Dictionary
&{USER}          name=Alice    role=learner    level=intermediate

*** Test Cases ***
Test Variables
    # Use scalar
    Log    Hello ${NAME}
    
    # Use list
    ${first_topic}=    Get From List    ${TOPICS}    0
    Should Be Equal    ${first_topic}    dsa
    
    Length Should Be    ${TOPICS}    6
    
    # Use dict
    Log    User: ${USER}[name], Role: ${USER}[role]
    Should Be Equal    ${USER}[name]    Alice
    
    # Dynamic variable
    ${current_time}=    Get Time    epoch
    Log    Current timestamp: ${current_time}
```

---

## 4. Resource Files

```robot
# resources/common.resource
*** Settings ***
Library    SeleniumLibrary
Library    Collections

*** Variables ***
${API_URL}    http://localhost:8000
${TIMEOUT}    10s

*** Keywords ***
Open App
    [Arguments]    ${url}=${API_URL}
    Open Browser    ${url}    chrome
    Maximize Browser Window
    Set Implicit Wait    ${TIMEOUT}

Close App
    Capture Page Screenshot    last_screen.png
    Close All Browsers

API GET
    [Arguments]    ${endpoint}
    [Documentation]    Make a GET request to the API
    ${response}=    GET    ${API_URL}${endpoint}
    Should Be Equal As Numbers    ${response.status_code}    200
    [Return]    ${response.json()}

API POST
    [Arguments]    ${endpoint}    ${body}
    [Documentation]    Make a POST request to the API
    ${headers}=    Create Dictionary    Content-Type=application/json
    ${response}=    POST    ${API_URL}${endpoint}
    ...    json=${body}
    ...    headers=${headers}
    [Return]    ${response}
```

---

## 5. API Testing with Robot Framework

```robot
*** Settings ***
Library    RequestsLibrary
Library    Collections
Library    JSONLibrary

*** Variables ***
${BASE_URL}    http://localhost:8000

*** Test Cases ***
Test Health Check
    [Tags]    api    smoke
    ${response}=    GET    ${BASE_URL}/health
    Should Be Equal As Numbers    ${response.status_code}    200
    ${body}=    Set Variable    ${response.json()}
    Should Be Equal    ${body}[status]    healthy

Test Get Topics
    [Tags]    api    topics
    ${response}=    GET    ${BASE_URL}/api/learn/topics
    Should Be Equal As Numbers    ${response.status_code}    200
    ${body}=    Set Variable    ${response.json()}
    Should Contain Key    ${body}    topics
    ${topic_count}=    Get Length    ${body}[topics]
    Should Be True    ${topic_count} >= 6

Test Chat Endpoint
    [Tags]    api    chat
    ${payload}=    Create Dictionary
    ...    message=What is a Python list?
    ...    topic=dsa
    ...    use_rag=${FALSE}
    ...    stream=${FALSE}
    ${headers}=    Create Dictionary    Content-Type=application/json
    ${response}=    POST    ${BASE_URL}/api/learn/chat
    ...    json=${payload}
    ...    headers=${headers}
    Should Be True    ${response.status_code} in [200, 503]

Test Quiz Generation
    [Tags]    api    quiz
    ${payload}=    Create Dictionary
    ...    topic=oop
    ...    difficulty=beginner
    ...    num_questions=${3}
    ${headers}=    Create Dictionary    Content-Type=application/json
    ${response}=    POST    ${BASE_URL}/api/quiz/generate
    ...    json=${payload}
    ...    headers=${headers}
    Should Be Equal As Numbers    ${response.status_code}    200
    ${body}=    Set Variable    ${response.json()}
    Should Contain Key    ${body}    questions

*** Keywords ***
Verify API Response
    [Arguments]    ${response}    ${expected_status}=200
    Should Be Equal As Numbers    ${response.status_code}    ${expected_status}
    ${body}=    Set Variable    ${response.json()}
    [Return]    ${body}
```

---

## 6. Running Robot Framework

```bash
# Run all tests
robot tests/

# Run specific test file
robot tests/test_api.robot

# Run with specific tag
robot --include smoke tests/

# Exclude slow tests
robot --exclude slow tests/

# Custom output directory
robot --outputdir results tests/

# Parallel execution (pabot)
pip install robotframework-pabot
pabot --processes 4 tests/

# View results
# → results/report.html
# → results/log.html
```
