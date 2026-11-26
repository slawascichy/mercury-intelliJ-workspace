# Raport pól indeksu (model 3.0)

Raport zawiera wyłącznie nazwy pól i liczby, bez wartości. Nazwy pól pochodzą ze schematu źródłowego, więc raportu nie udostępniamy dalej.

- Dokumentów: 22028880 (usuniętych 0), segmentów: 25, indeks utworzony w Lucene 7.x
- Pól w indeksie: 624, pól przechowanych w próbce 400 dokumentów: 308

## Liczności według rodzaju

| Rodzaj | Pola w indeksie | Przechowane w próbce |
|---|---:|---:|
| SYSTEM | 39 | 18 |
| RELATION | 37 | 18 |
| STRING | 349 | 189 |
| TEXT | 37 | 1 |
| NUMBER | 130 | 62 |
| DATE | 32 | 20 |
| OTHER | 0 | 0 |

## Atrybuty i typ docelowy (próbka)

Atrybutów: 209. Postacie w indeksie: {N=20, NS=62, S=126, ST=1}. Typ docelowy: {D=20, N=33, S=155, T=1}.

| Atrybut | Postacie | Akcja | Typ docelowy |
|---|---|---|---|
| HC | NS | MIX | S |
| HP | NS | MIX | S |
| absentCounter | NS | KEEP | N |
| activityId | NS | KEEP | N |
| addressGroupId | NS | KEEP | N |
| addressId | NS | KEEP | N |
| agencyCode | S | MIX | S |
| agent | S | MIX | S |
| agreementId | NS | KEEP | N |
| agreementType | S | MIX | S |
| agreementUniqueNumber | S | MIX | S |
| answer | S | MIX | S |
| apartmentNumber | NS | MIX | S |
| arpu | NS | MIX | S |
| bok | S | MIX | S |
| bos | S | MIX | S |
| bosId | NS | KEEP | N |
| bsAgreementNumber | S | MIX | S |
| bsCasePriority | S | MIX | S |
| bsClientId | NS | KEEP | N |
| bsContactAttemptNumber | NS | MIX | S |
| bsCrsCharge | NS | MIX | S |
| bsCrsClientAddress | S | MIX | S |
| bsCrsExecutionDate | N | KEEP | D (sekundy) |
| bsCrsFaultCategory | S | MIX | S |
| bsCrsInitiatorTeam | S | MIX | S |
| bsCrsInsertionDate | N | KEEP | D (sekundy) |
| bsCrsIsGlobalFault | S | MIX | S |
| bsCrsIsSmsNotification | S | MIX | S |
| bsCrsMailNotificationAddress | S | MIX | S |
| bsCrsPhoneNotificationNumber | S | MIX | S |
| bsCrsProcessStage | S | MIX | S |
| bsCrsProcessTeam | S | MIX | S |
| bsCrsReceiptDate | N | KEEP | D (sekundy) |
| bsCrsServiceStatus | S | MIX | S |
| bsCrsTechnology | S | MIX | S |
| bsDecisionDate | N | KEEP | D (sekundy) |
| bsDisconnectionDate | N | KEEP | D (sekundy) |
| bsDukCause | S | MIX | S |
| bsDukDecision | S | MIX | S |
| bsDukLogin | S | MIX | S |
| bsDukReason | S | MIX | S |
| bsInitiatorCause | S | MIX | S |
| bsInitiatorDecision | S | MIX | S |
| bsInitiatorReason | S | MIX | S |
| bsIsOfferChecked | S | MIX | S |
| bsIsOfferProposed | S | MIX | S |
| bsIsServiceChecked | S | MIX | S |
| bsOfferName | S | MIX | S |
| bsParentCaseId | NS | KEEP | N |
| bsPriceLevelList | S | MIX | S |
| bsProductName | S | MIX | S |
| bsServiceId | NS | KEEP | N |
| bsServiceName | S | MIX | S |
| bsServiceType | S | MIX | S |
| buildingNumber | NS | MIX | S |
| businessNetworkAreaId | NS | KEEP | N |
| caseType | S | MIX | S |
| city | S | MIX | S |
| code | S | MIX | S |
| cohort | NS | MIX | S |
| cohortType | S | MIX | S |
| cohotraType | S | MIX | S |
| comment | S | MIX | S |
| commune | S | MIX | S |
| community | S | MIX | S |
| companyId | S | MIX | S |
| companyName | S | MIX | S |
| conclusionDate | N | KEEP | D |
| connectionDate | N | KEEP | D |
| contactPhone | S | MIX | S |
| coordinationMeetingDate | N | KEEP | D |
| coordinationMeetingPlanedDate | N | KEEP | D |
| correlationId | NS | KEEP | N |
| cost | NS | MIX | S |
| country | S | MIX | S |
| county | S | MIX | S |
| creationDate | N | KEEP | D |
| crsCaseId | NS | KEEP | N |
| crsProcessInstanceId | NS | KEEP | N |
| customerEmail | S | MIX | S |
| customerId | NS | KEEP | N |
| dateFrom | N | KEEP | D |
| dateTo | N | KEEP | D |
| description | ST | MIX | T |
| dispatcherCode | S | MIX | S |
| dispositionCode | NS | MIX | S |
| duration | NS | MIX | S |
| durationTime | NS | MIX | S |
| emptyNest | NS | MIX | S |
| endDate | N | KEEP | D |
| flatId | NS | KEEP | N |
| flatNo | NS | MIX | S |
| forwardComment | S | MIX | S |
| fullname | S | MIX | S |
| functioningAcceptance | S | MIX | S |
| houseNo | NS | MIX | S |
| id | NS | KEEP | N |
| identityDocumentNumber | NS | MIX | S |
| identityDocumentSeries | S | MIX | S |
| identityDocumentType | S | MIX | S |
| idk | NS | MIX | S |
| index | S | MIX | S |
| installationAddressId | NS | KEEP | N |
| isBuffered | S | MIX | S |
| isCancel | S | MIX | S |
| isClearingRequired | S | MIX | S |
| isCompleted | S | MIX | S |
| isCompletedFilled | S | MIX | S |
| isDescriptive | S | MIX | S |
| isDocumentToSignActivity | S | MIX | S |
| isFaultFromComplaint | S | MIX | S |
| isLast | S | MIX | S |
| isPrevention | S | MIX | S |
| isPriority | S | MIX | S |
| isScheduledWithClient | S | MIX | S |
| isSelected | S | MIX | S |
| isSmsNotification | S | MIX | S |
| lastPh | S | MIX | S |
| lat | NS | MIX | S |
| latitude | NS | MIX | S |
| lng | NS | MIX | S |
| localNumber | NS | MIX | S |
| login | S | MIX | S |
| loginProvider | S | MIX | S |
| longitude | NS | MIX | S |
| loyaltyDate | N | KEEP | D |
| mailNotificationAddress | S | MIX | S |
| mainServiceCode | S | MIX | S |
| mainServiceName | S | MIX | S |
| manager | S | MIX | S |
| name | S | MIX | S |
| newConnection | S | MIX | S |
| newRealizator | S | MIX | S |
| newRealizatorCompany | S | MIX | S |
| newRealizatorFullName | S | MIX | S |
| nextQuestionId | NS | KEEP | N |
| notificationStatus | S | MIX | S |
| notificationType | S | MIX | S |
| number | S | MIX | S |
| offert | NS | MIX | S |
| oldRealizator | S | MIX | S |
| orderNumber | S | MIX | S |
| packageId | NS | KEEP | N |
| packageName | S | MIX | S |
| parentId | NS | KEEP | N |
| pesel | NS | PESEL | S |
| ph | S | MIX | S |
| phoneNotificationNumber | S | MIX | S |
| positionTime | N | KEEP | D |
| postCode | S | MIX | S |
| priority | S | MIX | S |
| processInstanceId | NS | KEEP | N |
| processStage | S | MIX | S |
| productId | NS | KEEP | N |
| productName | S | MIX | S |
| productSpecCode | S | MIX | S |
| protocolCityName | S | MIX | S |
| protocolDate | N | KEEP | D |
| questionnaireResult | S | MIX | S |
| questionnaireResultId | NS | KEEP | N |
| realization | NS | MIX | S |
| realizator | S | MIX | S |
| realizatorCode | S | MIX | S |
| receiver | S | MIX | S |
| receiverType | S | MIX | S |
| salesAgent | S | MIX | S |
| saturation | NS | MIX | S |
| scNumber | NS | MIX | S |
| serviceCharacteristic | S | MIX | S |
| serviceId | NS | KEEP | N |
| serviceName | S | MIX | S |
| serviceOrderId | NS | KEEP | N |
| serviceStatus | S | MIX | S |
| signatureCustomer | S | MIX | S |
| sla | NS | MIX | S |
| slotDetails | S | MIX | S |
| socketCount | NS | KEEP | N |
| source | S | MIX | S |
| sourceCaseId | NS | KEEP | N |
| sourceProcessInstanceId | NS | KEEP | N |
| startDate | N | KEEP | D |
| state | S | MIX | S |
| status | NS | KEEP | N |
| status1 | S | MIX | S |
| status2 | S | MIX | S |
| street | S | MIX | S |
| subject | S | MIX | S |
| suboffert | NS | MIX | S |
| subtype | S | MIX | S |
| surname | S | MIX | S |
| surveyDefinitionId | NS | KEEP | N |
| surveyName | S | MIX | S |
| surveyResult | S | MIX | S |
| surveyResultId | NS | KEEP | N |
| tag | S | MIX | S |
| technicianLogin | S | MIX | S |
| technology | S | MIX | S |
| technologyId | NS | KEEP | N |
| terminationDate | N | KEEP | D |
| text | S | MIX | S |
| type | S | MIX | S |
| typeName | S | MIX | S |
| unavailabilityId | NS | KEEP | N |
| userName | S | MIX | S |
| vindicationState | S | MIX | S |
| visitEndDate | N | KEEP | D |
| visitStartDate | N | KEEP | D |
| voivodeship | S | MIX | S |

## Pola przechowane w próbce

| Pole | Rodzaj | Akcja | Dokumenty | Wielowartościowe | Indeksowane | Doc values | Punkty | Uwaga |
|---|---|---|---:|---:|---|---|---|---|
| HC_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| HC_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| HP_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| HP_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| absentCounter_N | NUMBER | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| absentCounter_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| acceptance_mrc_Case_id | RELATION | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| activityId_N | NUMBER | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| activityId_S | STRING | MIX | 7 | 0 | tak | SORTED_SET | nie |  |
| activityList_mrc_Case_id | RELATION | KEEP | 2 | 1 | nie | SORTED_NUMERIC | tak |  |
| additionalActivityList_mrc_Case_id | RELATION | KEEP | 1 | 1 | nie | SORTED_NUMERIC | tak |  |
| addressGroupId_N | NUMBER | KEEP | 17 | 0 | nie | SORTED_NUMERIC | tak |  |
| addressGroupId_S | STRING | MIX | 17 | 0 | tak | SORTED_SET | nie |  |
| addressId_N | NUMBER | KEEP | 10 | 0 | nie | SORTED_NUMERIC | tak |  |
| addressId_S | STRING | MIX | 10 | 0 | tak | SORTED_SET | nie |  |
| address_mrc_Case_id | RELATION | KEEP | 9 | 0 | nie | SORTED_NUMERIC | tak |  |
| agencyCode_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| agent_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| agreementId_N | NUMBER | KEEP | 8 | 0 | nie | SORTED_NUMERIC | tak |  |
| agreementId_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| agreementList_mrc_Case_id | RELATION | KEEP | 3 | 1 | nie | SORTED_NUMERIC | tak |  |
| agreementType_S | STRING | MIX | 6 | 6 | tak | SORTED_SET | nie |  |
| agreementUniqueNumber_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| answer_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| apartmentNumber_N | NUMBER | MIX | 10 | 0 | nie | SORTED_NUMERIC | tak |  |
| apartmentNumber_S | STRING | MIX | 10 | 0 | tak | SORTED_SET | nie |  |
| appMobileDetails_mrc_Case_id | RELATION | KEEP | 10 | 0 | nie | SORTED_NUMERIC | tak |  |
| arpu_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| arpu_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| bok_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| bosId_N | NUMBER | KEEP | 67 | 0 | nie | SORTED_NUMERIC | tak |  |
| bosId_S | STRING | MIX | 67 | 0 | tak | SORTED_SET | nie |  |
| bos_S | STRING | MIX | 11 | 0 | tak | SORTED_SET | nie |  |
| bsAgreementNumber_S | STRING | MIX | 100 | 0 | tak | SORTED_SET | nie |  |
| bsCasePriority_S | STRING | MIX | 23 | 0 | tak | SORTED_SET | nie |  |
| bsClientId_N | NUMBER | KEEP | 16 | 0 | nie | SORTED_NUMERIC | tak |  |
| bsClientId_S | STRING | MIX | 16 | 0 | tak | SORTED_SET | nie |  |
| bsContactAttemptNumber_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| bsContactAttemptNumber_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| bsCrsCharge_N | NUMBER | MIX | 7 | 0 | nie | SORTED_NUMERIC | tak |  |
| bsCrsCharge_S | STRING | MIX | 7 | 0 | tak | SORTED_SET | nie |  |
| bsCrsClientAddress_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| bsCrsExecutionDate_N | DATE | KEEP | 79 | 0 | nie | SORTED_NUMERIC | tak | data w sekundach (10 cyfr, po dopisaniu 000 w zakresie 1900-2100), wykryta z próbki |
| bsCrsFaultCategory_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| bsCrsInitiatorTeam_S | STRING | MIX | 19 | 0 | tak | SORTED_SET | nie |  |
| bsCrsInsertionDate_N | DATE | KEEP | 82 | 0 | nie | SORTED_NUMERIC | tak | data w sekundach (10 cyfr, po dopisaniu 000 w zakresie 1900-2100), wykryta z próbki |
| bsCrsIsGlobalFault_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| bsCrsIsSmsNotification_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| bsCrsMailNotificationAddress_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| bsCrsPhoneNotificationNumber_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| bsCrsProcessStage_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| bsCrsProcessTeam_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| bsCrsReceiptDate_N | DATE | KEEP | 21 | 0 | nie | SORTED_NUMERIC | tak | data w sekundach (10 cyfr, po dopisaniu 000 w zakresie 1900-2100), wykryta z próbki |
| bsCrsServiceStatus_S | STRING | MIX | 82 | 0 | tak | SORTED_SET | nie |  |
| bsCrsTechnology_S | STRING | MIX | 82 | 0 | tak | SORTED_SET | nie |  |
| bsDecisionDate_N | DATE | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak | data w sekundach (10 cyfr, po dopisaniu 000 w zakresie 1900-2100), wykryta z próbki |
| bsDisconnectionDate_N | DATE | KEEP | 9 | 0 | nie | SORTED_NUMERIC | tak | data w sekundach (10 cyfr, po dopisaniu 000 w zakresie 1900-2100), wykryta z próbki |
| bsDukCause_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| bsDukDecision_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| bsDukLogin_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| bsDukReason_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| bsInitiatorCause_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| bsInitiatorDecision_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| bsInitiatorReason_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| bsIsOfferChecked_S | STRING | MIX | 15 | 0 | tak | SORTED_SET | nie |  |
| bsIsOfferProposed_S | STRING | MIX | 15 | 0 | tak | SORTED_SET | nie |  |
| bsIsServiceChecked_S | STRING | MIX | 98 | 0 | tak | SORTED_SET | nie |  |
| bsOfferName_S | STRING | MIX | 15 | 0 | tak | SORTED_SET | nie |  |
| bsParentCaseId_N | NUMBER | KEEP | 31 | 0 | nie | SORTED_NUMERIC | tak |  |
| bsParentCaseId_S | STRING | MIX | 31 | 0 | tak | SORTED_SET | nie |  |
| bsPriceLevelList_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| bsProductName_S | STRING | MIX | 92 | 0 | tak | SORTED_SET | nie |  |
| bsServiceId_N | NUMBER | KEEP | 98 | 0 | nie | SORTED_NUMERIC | tak |  |
| bsServiceId_S | STRING | MIX | 98 | 0 | tak | SORTED_SET | nie |  |
| bsServiceName_S | STRING | MIX | 98 | 0 | tak | SORTED_SET | nie |  |
| bsServiceType_S | STRING | MIX | 98 | 0 | tak | SORTED_SET | nie |  |
| buildingNumber_N | NUMBER | MIX | 9 | 0 | nie | SORTED_NUMERIC | tak |  |
| buildingNumber_S | STRING | MIX | 14 | 0 | tak | SORTED_SET | nie |  |
| businessNetworkAreaId_N | NUMBER | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| businessNetworkAreaId_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| businessNetworkAreaList_mrc_Case_id | RELATION | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| caseType_S | STRING | MIX | 3 | 3 | tak | SORTED_SET | nie |  |
| city_S | STRING | MIX | 18 | 0 | tak | SORTED_SET | nie |  |
| client_mrc_Case_id | RELATION | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| code_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| cohortType_S | STRING | MIX | 9 | 0 | tak | SORTED_SET | nie |  |
| cohort_N | NUMBER | MIX | 11 | 0 | nie | SORTED_NUMERIC | tak |  |
| cohort_S | STRING | MIX | 11 | 0 | tak | SORTED_SET | nie |  |
| cohotraType_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| comment_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| commune_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| community_S | STRING | MIX | 14 | 0 | tak | SORTED_SET | nie |  |
| companyId_S | STRING | MIX | 91 | 0 | tak | SORTED_SET | nie |  |
| companyName_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| conclusionDate_N | DATE | KEEP | 6 | 0 | nie | SORTED_NUMERIC | tak |  |
| connectionDate_N | DATE | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| contactPhone_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| coordinationMeetingDate_N | DATE | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| coordinationMeetingPlanedDate_N | DATE | KEEP | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| correlationId_N | NUMBER | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| correlationId_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| cost_N | NUMBER | MIX | 7 | 0 | nie | SORTED_NUMERIC | tak |  |
| cost_S | STRING | MIX | 7 | 0 | tak | SORTED_SET | nie |  |
| country_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| county_S | STRING | MIX | 17 | 0 | tak | SORTED_SET | nie |  |
| creationDate_N | DATE | KEEP | 67 | 0 | nie | SORTED_NUMERIC | tak |  |
| crsCaseId_N | NUMBER | KEEP | 10 | 0 | nie | SORTED_NUMERIC | tak |  |
| crsCaseId_S | STRING | MIX | 10 | 0 | tak | SORTED_SET | nie |  |
| crsProcessInstanceId_N | NUMBER | KEEP | 5 | 0 | nie | SORTED_NUMERIC | tak |  |
| crsProcessInstanceId_S | STRING | MIX | 5 | 0 | tak | SORTED_SET | nie |  |
| customerEmail_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| customerId_N | NUMBER | KEEP | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| customerId_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| customer_mrc_Case_id | RELATION | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| dateFrom_N | DATE | KEEP | 6 | 0 | nie | SORTED_NUMERIC | tak |  |
| dateTo_N | DATE | KEEP | 6 | 0 | nie | SORTED_NUMERIC | tak |  |
| defectQuestionnaire_mrc_Case_id | RELATION | KEEP | 5 | 0 | nie | SORTED_NUMERIC | tak |  |
| description_S | STRING | MIX | 5 | 0 | tak | SORTED_SET | nie |  |
| description_T | TEXT | MIX | 5 | 0 | tak | NONE | nie |  |
| detailsFault_mrc_Case_id | RELATION | KEEP | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| deviceIssuedList_mrc_Case_id | RELATION | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| deviceReturnedList_mrc_Case_id | RELATION | KEEP | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| dispatcherCode_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| dispositionCode_N | NUMBER | MIX | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| dispositionCode_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| durationTime_N | NUMBER | MIX | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| durationTime_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| duration_N | NUMBER | MIX | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| duration_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| emptyNest_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| emptyNest_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| endDate_N | DATE | KEEP | 31 | 0 | nie | SORTED_NUMERIC | tak |  |
| extendedDetails_mrc_Case_id | RELATION | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| flatId_N | NUMBER | KEEP | 10 | 0 | nie | SORTED_NUMERIC | tak |  |
| flatId_S | STRING | MIX | 10 | 0 | tak | SORTED_SET | nie |  |
| flatNo_N | NUMBER | MIX | 4 | 0 | nie | SORTED_NUMERIC | tak |  |
| flatNo_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| forwardComment_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| fullname_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| functioningAcceptance_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| gpsPosition_mrc_Case_id | RELATION | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| houseNo_N | NUMBER | MIX | 4 | 0 | nie | SORTED_NUMERIC | tak |  |
| houseNo_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| id_N | NUMBER | KEEP | 4 | 0 | nie | SORTED_NUMERIC | tak |  |
| id_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| identityDocumentNumber_N | NUMBER | MIX | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| identityDocumentNumber_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| identityDocumentSeries_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| identityDocumentType_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| idk_N | NUMBER | MIX | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| idk_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| index_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| installationAddressId_N | NUMBER | KEEP | 4 | 0 | nie | SORTED_NUMERIC | tak |  |
| installationAddressId_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| isBuffered_S | STRING | MIX | 6 | 0 | tak | SORTED_SET | nie |  |
| isCancel_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| isClearingRequired_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| isCompletedFilled_S | STRING | MIX | 7 | 0 | tak | SORTED_SET | nie |  |
| isCompleted_S | STRING | MIX | 7 | 0 | tak | SORTED_SET | nie |  |
| isDescriptive_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| isDocumentToSignActivity_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| isFaultFromComplaint_S | STRING | MIX | 5 | 0 | tak | SORTED_SET | nie |  |
| isLast_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| isPrevention_S | STRING | MIX | 5 | 0 | tak | SORTED_SET | nie |  |
| isPriority_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| isScheduledWithClient_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| isSelected_S | STRING | MIX | 82 | 0 | tak | SORTED_SET | nie |  |
| isSmsNotification_S | STRING | MIX | 5 | 0 | tak | SORTED_SET | nie |  |
| lastPh_S | STRING | MIX | 7 | 0 | tak | SORTED_SET | nie |  |
| lat_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| lat_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| latitude_N | NUMBER | MIX | 100 | 0 | nie | SORTED_NUMERIC | tak |  |
| latitude_S | STRING | MIX | 100 | 0 | tak | SORTED_SET | nie |  |
| lng_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| lng_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| localNumber_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| localNumber_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| loginProvider_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| login_S | STRING | MIX | 95 | 0 | tak | SORTED_SET | nie |  |
| longitude_N | NUMBER | MIX | 100 | 0 | nie | SORTED_NUMERIC | tak |  |
| longitude_S | STRING | MIX | 100 | 0 | tak | SORTED_SET | nie |  |
| loyaltyDate_N | DATE | KEEP | 24 | 0 | nie | SORTED_NUMERIC | tak |  |
| mailNotificationAddress_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| mainServiceCode_S | STRING | MIX | 67 | 0 | tak | SORTED_SET | nie |  |
| mainServiceName_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| manager_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| mrc_Case_id | SYSTEM | KEEP | 400 | 0 | tak | SORTED | nie |  |
| mrc_bpmProcessId | SYSTEM | KEEP | 26 | 0 | nie | SORTED_NUMERIC | tak |  |
| mrc_createDate | SYSTEM | KEEP | 400 | 0 | nie | SORTED_NUMERIC | tak |  |
| mrc_dueDate | SYSTEM | KEEP | 31 | 0 | nie | SORTED_NUMERIC | tak |  |
| mrc_endDate | SYSTEM | KEEP | 27 | 0 | nie | SORTED_NUMERIC | tak |  |
| mrc_grGroupCase_id | SYSTEM | KEEP | 400 | 0 | tak | SORTED | nie |  |
| mrc_grKtmKtmNumber_id | SYSTEM | KEEP | 4 | 0 | tak | SORTED | nie |  |
| mrc_grSrcName | SYSTEM | KEEP | 400 | 0 | tak | NONE | nie |  |
| mrc_grSrcValue | SYSTEM | KEEP | 400 | 0 | tak | SORTED | nie |  |
| mrc_lastModifyDate | SYSTEM | KEEP | 400 | 0 | nie | SORTED_NUMERIC | tak |  |
| mrc_parentFields | SYSTEM | KEEP | 125 | 0 | tak | SORTED_SET | nie |  |
| mrc_parentTypes | SYSTEM | KEEP | 125 | 4 | tak | SORTED_SET | nie |  |
| mrc_priceValue | SYSTEM | KEEP | 343 | 0 | nie | SORTED_NUMERIC | tak |  |
| mrc_typeCodeName | SYSTEM | KEEP | 400 | 0 | tak | NONE | nie |  |
| mrc_typeCodeValue | SYSTEM | KEEP | 400 | 0 | tak | SORTED | nie |  |
| mrc_typeKindName | SYSTEM | KEEP | 400 | 0 | tak | NONE | nie |  |
| mrc_typeKindValue | SYSTEM | KEEP | 400 | 0 | tak | SORTED | nie |  |
| mrc_typeTypeCase_id | SYSTEM | KEEP | 400 | 0 | tak | SORTED | nie |  |
| name_S | STRING | MIX | 79 | 0 | tak | SORTED_SET | nie |  |
| newConnection_S | STRING | MIX | 6 | 0 | tak | SORTED_SET | nie |  |
| newRealizatorCompany_S | STRING | MIX | 6 | 0 | tak | SORTED_SET | nie |  |
| newRealizatorFullName_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| newRealizator_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| nextQuestionId_N | NUMBER | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| nextQuestionId_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| notificationStatus_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| notificationType_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| number_S | STRING | MIX | 6 | 0 | tak | SORTED_SET | nie |  |
| offert_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| offert_S | STRING | MIX | 1 | 1 | tak | SORTED_SET | nie |  |
| oldRealizator_S | STRING | MIX | 6 | 0 | tak | SORTED_SET | nie |  |
| orderNumber_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| packageId_N | NUMBER | KEEP | 10 | 0 | nie | SORTED_NUMERIC | tak |  |
| packageId_S | STRING | MIX | 10 | 0 | tak | SORTED_SET | nie |  |
| packageName_S | STRING | MIX | 10 | 0 | tak | SORTED_SET | nie |  |
| parentId_N | NUMBER | KEEP | 61 | 0 | nie | SORTED_NUMERIC | tak |  |
| parentId_S | STRING | MIX | 61 | 0 | tak | SORTED_SET | nie |  |
| pesel_N | NUMBER | PESEL | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| pesel_S | STRING | PESEL | 2 | 0 | tak | SORTED_SET | nie |  |
| ph_S | STRING | MIX | 10 | 8 | tak | SORTED_SET | nie |  |
| phoneNotificationNumber_S | STRING | MIX | 5 | 0 | tak | SORTED_SET | nie |  |
| positionTime_N | DATE | KEEP | 92 | 0 | nie | SORTED_NUMERIC | tak | data wykryta po kształcie wartości (12-13 cyfr) |
| postCode_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| priority_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| processInstanceId_N | NUMBER | KEEP | 5 | 0 | nie | SORTED_NUMERIC | tak |  |
| processInstanceId_S | STRING | MIX | 5 | 0 | tak | SORTED_SET | nie |  |
| processStage_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| productId_N | NUMBER | KEEP | 70 | 0 | nie | SORTED_NUMERIC | tak |  |
| productId_S | STRING | MIX | 70 | 0 | tak | SORTED_SET | nie |  |
| productName_S | STRING | MIX | 67 | 0 | tak | SORTED_SET | nie |  |
| productSpecCode_S | STRING | MIX | 67 | 0 | tak | SORTED_SET | nie |  |
| protocolCityName_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| protocolDate_N | DATE | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| questionnaireResultId_N | NUMBER | KEEP | 10 | 0 | nie | SORTED_NUMERIC | tak |  |
| questionnaireResultId_S | STRING | MIX | 10 | 0 | tak | SORTED_SET | nie |  |
| questionnaireResult_S | STRING | MIX | 10 | 0 | tak | SORTED_SET | nie |  |
| realization_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| realization_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| realizatorCode_S | STRING | MIX | 9 | 0 | tak | SORTED_SET | nie |  |
| realizator_S | STRING | MIX | 3 | 3 | tak | SORTED_SET | nie |  |
| receiverType_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| receiver_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| salesAgent_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| saturation_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| saturation_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| scNumber_N | NUMBER | MIX | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| scNumber_S | STRING | MIX | 7 | 0 | tak | SORTED_SET | nie |  |
| serviceCharacteristic_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| serviceFunctioningAcceptanceList_mrc_Case_id | RELATION | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| serviceId_N | NUMBER | KEEP | 68 | 0 | nie | SORTED_NUMERIC | tak |  |
| serviceId_S | STRING | MIX | 68 | 0 | tak | SORTED_SET | nie |  |
| serviceList_mrc_Case_id | RELATION | KEEP | 8 | 7 | nie | SORTED_NUMERIC | tak |  |
| serviceName_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| serviceOrderId_N | NUMBER | KEEP | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| serviceOrderId_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| serviceStatus_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| signatureCustomer_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| sla_N | NUMBER | MIX | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| sla_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| slotDetails_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| socketCount_N | NUMBER | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| socketCount_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| sourceCaseId_N | NUMBER | KEEP | 8 | 0 | nie | SORTED_NUMERIC | tak |  |
| sourceCaseId_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| sourceProcessInstanceId_N | NUMBER | KEEP | 8 | 0 | nie | SORTED_NUMERIC | tak |  |
| sourceProcessInstanceId_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| source_S | STRING | MIX | 12 | 2 | tak | SORTED_SET | nie |  |
| startDate_N | DATE | KEEP | 63 | 0 | nie | SORTED_NUMERIC | tak |  |
| state_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |
| status1_S | STRING | MIX | 2 | 2 | tak | SORTED_SET | nie |  |
| status2_S | STRING | MIX | 2 | 2 | tak | SORTED_SET | nie |  |
| status_N | NUMBER | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| status_S | STRING | MIX | 19 | 12 | tak | SORTED_SET | nie |  |
| street_S | STRING | MIX | 17 | 0 | tak | SORTED_SET | nie |  |
| subject_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| suboffert_N | NUMBER | MIX | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| suboffert_S | STRING | MIX | 1 | 1 | tak | SORTED_SET | nie |  |
| subtype_S | STRING | MIX | 3 | 1 | tak | SORTED_SET | nie |  |
| surname_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| surveyDefinitionId_N | NUMBER | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| surveyDefinitionId_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| surveyName_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| surveyResultId_N | NUMBER | KEEP | 3 | 0 | nie | SORTED_NUMERIC | tak |  |
| surveyResultId_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| surveyResult_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| tag_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| technicianLogin_S | STRING | MIX | 6 | 0 | tak | SORTED_SET | nie |  |
| technologyId_N | NUMBER | KEEP | 66 | 0 | nie | SORTED_NUMERIC | tak |  |
| technologyId_S | STRING | MIX | 66 | 0 | tak | SORTED_SET | nie |  |
| technology_S | STRING | MIX | 78 | 0 | tak | SORTED_SET | nie |  |
| terminationDate_N | DATE | KEEP | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| text_S | STRING | MIX | 8 | 0 | tak | SORTED_SET | nie |  |
| timeSlotList_mrc_Case_id | RELATION | KEEP | 2 | 0 | nie | SORTED_NUMERIC | tak |  |
| typeName_S | STRING | MIX | 67 | 0 | tak | SORTED_SET | nie |  |
| type_S | STRING | MIX | 78 | 0 | tak | SORTED_SET | nie |  |
| unavailabilityId_N | NUMBER | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| unavailabilityId_S | STRING | MIX | 1 | 0 | tak | SORTED_SET | nie |  |
| userName_S | STRING | MIX | 3 | 0 | tak | SORTED_SET | nie |  |
| vindicationState_S | STRING | MIX | 2 | 0 | tak | SORTED_SET | nie |  |
| visitEndDate_N | DATE | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| visitStartDate_N | DATE | KEEP | 1 | 0 | nie | SORTED_NUMERIC | tak |  |
| voivodeship_S | STRING | MIX | 4 | 0 | tak | SORTED_SET | nie |  |

## Do przeglądu

### Ostrzeżenia dat (0)

Brak.

### Zostają bez zmian (KEEP) (89)

absentCounter_N, acceptance_mrc_Case_id, activityId_N, activityList_mrc_Case_id, additionalActivityList_mrc_Case_id, addressGroupId_N, addressId_N, address_mrc_Case_id, agreementId_N, agreementList_mrc_Case_id, appMobileDetails_mrc_Case_id, bosId_N, bsClientId_N, bsCrsExecutionDate_N, bsCrsInsertionDate_N, bsCrsReceiptDate_N, bsDecisionDate_N, bsDisconnectionDate_N, bsParentCaseId_N, bsServiceId_N, businessNetworkAreaId_N, businessNetworkAreaList_mrc_Case_id, client_mrc_Case_id, conclusionDate_N, connectionDate_N, coordinationMeetingDate_N, coordinationMeetingPlanedDate_N, correlationId_N, creationDate_N, crsCaseId_N, crsProcessInstanceId_N, customerId_N, customer_mrc_Case_id, dateFrom_N, dateTo_N, defectQuestionnaire_mrc_Case_id, detailsFault_mrc_Case_id, deviceIssuedList_mrc_Case_id, deviceReturnedList_mrc_Case_id, endDate_N, extendedDetails_mrc_Case_id, flatId_N, gpsPosition_mrc_Case_id, id_N, installationAddressId_N, loyaltyDate_N, mrc_Case_id, mrc_bpmProcessId, mrc_createDate, mrc_dueDate, mrc_endDate, mrc_grGroupCase_id, mrc_grKtmKtmNumber_id, mrc_grSrcName, mrc_grSrcValue, mrc_lastModifyDate, mrc_parentFields, mrc_parentTypes, mrc_priceValue, mrc_typeCodeName, mrc_typeCodeValue, mrc_typeKindName, mrc_typeKindValue, mrc_typeTypeCase_id, nextQuestionId_N, packageId_N, parentId_N, positionTime_N, processInstanceId_N, productId_N, protocolDate_N, questionnaireResultId_N, serviceFunctioningAcceptanceList_mrc_Case_id, serviceId_N, serviceList_mrc_Case_id, serviceOrderId_N, socketCount_N, sourceCaseId_N, sourceProcessInstanceId_N, startDate_N, status_N, surveyDefinitionId_N, surveyResultId_N, technologyId_N, terminationDate_N, timeSlotList_mrc_Case_id, unavailabilityId_N, visitEndDate_N, visitStartDate_N

### PESEL (rok zachowany, reszta generowana) (2)

pesel_N, pesel_S

### Mieszane (MIX): liczby (28)

HC_N, HP_N, apartmentNumber_N, arpu_N, bsContactAttemptNumber_N, bsCrsCharge_N, buildingNumber_N, cohort_N, cost_N, dispositionCode_N, durationTime_N, duration_N, emptyNest_N, flatNo_N, houseNo_N, identityDocumentNumber_N, idk_N, lat_N, latitude_N, lng_N, localNumber_N, longitude_N, offert_N, realization_N, saturation_N, scNumber_N, sla_N, suboffert_N

### Mieszane (MIX): tekst (189)

HC_S, HP_S, absentCounter_S, activityId_S, addressGroupId_S, addressId_S, agencyCode_S, agent_S, agreementId_S, agreementType_S, agreementUniqueNumber_S, answer_S, apartmentNumber_S, arpu_S, bok_S, bosId_S, bos_S, bsAgreementNumber_S, bsCasePriority_S, bsClientId_S, bsContactAttemptNumber_S, bsCrsCharge_S, bsCrsClientAddress_S, bsCrsFaultCategory_S, bsCrsInitiatorTeam_S, bsCrsIsGlobalFault_S, bsCrsIsSmsNotification_S, bsCrsMailNotificationAddress_S, bsCrsPhoneNotificationNumber_S, bsCrsProcessStage_S, bsCrsProcessTeam_S, bsCrsServiceStatus_S, bsCrsTechnology_S, bsDukCause_S, bsDukDecision_S, bsDukLogin_S, bsDukReason_S, bsInitiatorCause_S, bsInitiatorDecision_S, bsInitiatorReason_S, bsIsOfferChecked_S, bsIsOfferProposed_S, bsIsServiceChecked_S, bsOfferName_S, bsParentCaseId_S, bsPriceLevelList_S, bsProductName_S, bsServiceId_S, bsServiceName_S, bsServiceType_S, buildingNumber_S, businessNetworkAreaId_S, caseType_S, city_S, code_S, cohortType_S, cohort_S, cohotraType_S, comment_S, commune_S, community_S, companyId_S, companyName_S, contactPhone_S, correlationId_S, cost_S, country_S, county_S, crsCaseId_S, crsProcessInstanceId_S, customerEmail_S, customerId_S, description_S, description_T, dispatcherCode_S, dispositionCode_S, durationTime_S, duration_S, emptyNest_S, flatId_S, flatNo_S, forwardComment_S, fullname_S, functioningAcceptance_S, houseNo_S, id_S, identityDocumentNumber_S, identityDocumentSeries_S, identityDocumentType_S, idk_S, index_S, installationAddressId_S, isBuffered_S, isCancel_S, isClearingRequired_S, isCompletedFilled_S, isCompleted_S, isDescriptive_S, isDocumentToSignActivity_S, isFaultFromComplaint_S, isLast_S, isPrevention_S, isPriority_S, isScheduledWithClient_S, isSelected_S, isSmsNotification_S, lastPh_S, lat_S, latitude_S, lng_S, localNumber_S, loginProvider_S, login_S, longitude_S, mailNotificationAddress_S, mainServiceCode_S, mainServiceName_S, manager_S, name_S, newConnection_S, newRealizatorCompany_S, newRealizatorFullName_S, newRealizator_S, nextQuestionId_S, notificationStatus_S, notificationType_S, number_S, offert_S, oldRealizator_S, orderNumber_S, packageId_S, packageName_S, parentId_S, ph_S, phoneNotificationNumber_S, postCode_S, priority_S, processInstanceId_S, processStage_S, productId_S, productName_S, productSpecCode_S, protocolCityName_S, questionnaireResultId_S, questionnaireResult_S, realization_S, realizatorCode_S, realizator_S, receiverType_S, receiver_S, salesAgent_S, saturation_S, scNumber_S, serviceCharacteristic_S, serviceId_S, serviceName_S, serviceOrderId_S, serviceStatus_S, signatureCustomer_S, sla_S, slotDetails_S, socketCount_S, sourceCaseId_S, sourceProcessInstanceId_S, source_S, state_S, status1_S, status2_S, status_S, street_S, subject_S, suboffert_S, subtype_S, surname_S, surveyDefinitionId_S, surveyName_S, surveyResultId_S, surveyResult_S, tag_S, technicianLogin_S, technologyId_S, technology_S, text_S, typeName_S, type_S, unavailabilityId_S, userName_S, vindicationState_S, voivodeship_S

## Konfiguracja domyślna (wykryta z próbki)

Zapisz jako plik właściwości i popraw ręcznie, jeśli trzeba. Typ docelowy: S (String), N (liczba), T (Text), D (Date).

```properties
# Konfiguracja typów atrybutów po anonimizacji (lu2hgdb)
# Typ docelowy: S (String), N (liczba), T (Text), D (Date). Wzorce nazw atrybutów (bez _S/_N/_T)
# rozdzielone przecinkami, * zastępuje dowolny ciąg. Lista indywidualna wygrywa z domyślnym.
pesel.type=S
mix.number.default=S
mix.number.S=
mix.number.N=
mix.number.T=
mix.number.D=
mix.string.default=S
mix.string.S=
mix.string.N=
mix.string.T=
mix.string.D=
# Daty w milisekundach spoza reguły wbudowanej (słowo date w nazwie)
date.fields=positionTime
# Daty zapisane w sekundach (10 cyfr; przy ładowaniu mnożone przez 1000)
date.seconds=bsCrsExecutionDate,bsCrsInsertionDate,bsCrsReceiptDate,bsDecisionDate,bsDisconnectionDate
```
