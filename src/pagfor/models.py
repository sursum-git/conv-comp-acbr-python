"""Dados de pagamentos a fornecedores e de remessas."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Literal


@dataclass(frozen=True, slots=True)
class BankAccount:
    bank_code: str
    branch_number: str
    branch_digit: str
    account_number: str
    account_digit: str
    branch_account_digit: str | None = None
    account_type: str | None = None
    payment_account_number: str | None = None


@dataclass(frozen=True, slots=True)
class Company:
    name: str
    tax_id: str
    bank_account: BankAccount
    agreement_code: str


@dataclass(frozen=True, slots=True)
class Beneficiary:
    name: str
    tax_id: str
    bank_account: BankAccount


@dataclass(frozen=True, slots=True)
class AccountPayment:
    """Pagamento em conta com os dados de transferência fornecidos pelo chamador."""

    beneficiary: Beneficiary
    payment_date: date
    amount: Decimal
    reference: str
    clearing_house_code: str
    transfer_method: str | None = None
    transfer_code: str | None = None
    ispb: str | None = None
    bb_conventional_b: bool = False


@dataclass(frozen=True, slots=True)
class BanrisulTransferReschedule:
    """Nova data de um crédito interno Banrisul já agendado."""

    original_payment: AccountPayment
    new_payment_date: date


@dataclass(frozen=True, slots=True)
class BBTedPayment:
    """TED BB com forma explícita de titularidade, sem alterar o padrão 03."""

    payment: AccountPayment
    form: Literal["41", "43"]


@dataclass(frozen=True, slots=True)
class SantanderJudicialTedPayment:
    """TED judicial Santander com processo e identificação do executado."""

    payment: AccountPayment
    process_number: str
    defendant_tax_id: str


@dataclass(frozen=True, slots=True)
class SantanderFinancialInstitutionTedPayment:
    """TED Santander cujo beneficiário é uma instituição financeira."""

    payment: AccountPayment


@dataclass(frozen=True, slots=True)
class SicrediAccountDocument:
    """Dados opcionais do documento no segmento B de pagamento Sicredi."""

    due_date: date | None = None
    document_amount: Decimal = Decimal("0")


@dataclass(frozen=True, slots=True)
class SicoobSiapePayrollPayment:
    """Pagamento de folha com identificação SIAPE no segmento A Sicoob."""

    payment: AccountPayment
    agency_code: str
    uapg: str
    management_unit: str
    functional_status: str | None = None


@dataclass(frozen=True, slots=True)
class BBAccountScheduleCancellation:
    """Exclusão BB de um agendamento em conta reproduzido do pagamento original."""

    original_payment: AccountPayment | BBTedPayment


@dataclass(frozen=True, slots=True)
class BBJudicialDepositPayment:
    """Pagamento de depósito judicial BB identificado no segmento A."""

    payment: AccountPayment
    judicial_identifier: str


@dataclass(frozen=True, slots=True)
class BBComplementaryInformation:
    """Duas mensagens W de até 80 caracteres por informação complementar."""

    usage: Literal["1", "2"]
    information_1: str = ""
    information_2: str = ""


@dataclass(frozen=True, slots=True)
class BBPaymentWithComplementaryInformation:
    """Arrecadação ou guia tributária BB acompanhada de informações W."""

    payment: "ConcessionPayment | GpsPayment | DarfPayment | DarfSimplesPayment | DarfContributorPayment | GareSpPayment | DarjPayment | IpvaPayment | DpvatPayment | LicensingPayment | BBTaxSegmentBPayment"
    information: tuple[BBComplementaryInformation, ...]


@dataclass(frozen=True, slots=True)
class Cnab240Retention:
    """Retenções e ajustes do segmento C genérico de fornecedores CNAB 240."""

    income_tax: Decimal = Decimal("0")
    service_tax: Decimal = Decimal("0")
    financial_operations_tax: Decimal = Decimal("0")
    other_deductions: Decimal = Decimal("0")
    other_additions: Decimal = Decimal("0")
    substitute_account: BankAccount | None = None
    social_security: Decimal = Decimal("0")
    payment_account: str = ""


@dataclass(frozen=True, slots=True)
class BBRetentionPayment:
    """Pagamento em conta BB acompanhado de um ou mais segmentos C de retenção."""

    payment: "AccountPayment | BBTedPayment | AcbrSupplierSegmentBPayment"
    retentions: tuple[Cnab240Retention, ...]


@dataclass(frozen=True, slots=True)
class BBAccountMessagePayment:
    """Pagamento BB em conta com mensagem no segmento A."""

    payment: "AccountPayment | BBTedPayment | AcbrSupplierSegmentBPayment | BBRetentionPayment | BBAccountScheduleCancellation"
    message: str


@dataclass(frozen=True, slots=True)
class SicoobAccountMessagePayment:
    """Pagamento em conta Sicoob com informação 2 do segmento A."""

    payment: "AccountPayment | AcbrSupplierSegmentBPayment | AcbrSupplierSegmentCPayment"
    message: str


@dataclass(frozen=True, slots=True)
class BradescoRetentionPayment:
    """Pagamento Bradesco acompanhado de um ou mais segmentos C."""

    payment: "AccountPayment | AcbrSupplierSegmentBPayment | BradescoAuthenticatedPayment"
    retentions: tuple[Cnab240Retention, ...]


@dataclass(frozen=True, slots=True)
class IdentifiedParty:
    """Pessoa física ou jurídica identificada por nome e CPF ou CNPJ."""

    name: str
    tax_id: str


@dataclass(frozen=True, slots=True)
class PostalAddress:
    """Endereço postal reutilizável nos leiautes que exigem identificação física."""

    street: str
    number: str
    city: str
    postal_code: str
    state: str
    complement: str = ""
    neighborhood: str = ""


@dataclass(frozen=True, slots=True)
class InterPayrollPayment:
    """Pagamento de folha Inter com data de crédito e endereço do empregado."""

    payment: AccountPayment
    credit_date: date
    address: PostalAddress | None = None


@dataclass(frozen=True, slots=True)
class CaixaPayrollPayment:
    """Crédito de folha Caixa com o endereço obrigatório do segmento B."""

    payment: AccountPayment
    address: PostalAddress


@dataclass(frozen=True, slots=True)
class CaixaRetentionPayment:
    """Pagamento Caixa em conta acompanhado de um ou mais segmentos C de retenção."""

    payment: "AccountPayment | AcbrSupplierSegmentBPayment"
    retentions: tuple[Cnab240Retention, ...]


@dataclass(frozen=True, slots=True)
class CaixaInstallmentPayment:
    """Agendamento Caixa com parâmetros de parcelamento no segmento A."""

    payment: "AccountPayment | CaixaRetentionPayment | AcbrSupplierSegmentBPayment | CaixaOrderPayment | CaixaJudicialDepositPayment"
    installments: int
    block_remaining: bool
    frequency: Literal["1", "2", "3"]
    day_or_period: int
    installment_number: int = 0


@dataclass(frozen=True, slots=True)
class BradescoOrderPayment:
    """OP Bradesco com os campos contratuais A e complementos do segmento B.

    ``destination_account`` e ``clearing_house_code`` ocupam o segmento A tal
    como foram informados. Em OP eles dependem do convênio e não representam
    necessariamente uma conta de crédito do favorecido.
    """

    beneficiary: IdentifiedParty
    destination_account: BankAccount
    clearing_house_code: str
    payment_date: date
    amount: Decimal
    reference: str
    receipt_message: str = ""
    address: PostalAddress | None = None
    due_date: date | None = None
    document_amount: Decimal = Decimal("0")
    abatement: Decimal = Decimal("0")
    discount: Decimal = Decimal("0")
    interest: Decimal = Decimal("0")
    penalty: Decimal = Decimal("0")
    beneficiary_document: str = ""
    notice: int = 0


@dataclass(frozen=True, slots=True)
class BradescoCheckPayment(BradescoOrderPayment):
    """Cheque administrativo Bradesco; dados de destino conforme o convênio."""


@dataclass(frozen=True, slots=True)
class BradescoAuthenticatedPayment(BradescoOrderPayment):
    """Pagamento com autenticação, forma 20, com dados fornecidos pelo convênio."""


@dataclass(frozen=True, slots=True)
class SafraPayrollPayment:
    """Crédito de folha Safra com os dados adicionais do segmento B."""

    payment: AccountPayment
    address: PostalAddress
    employee_registration: str = ""
    email: str = ""
    mobile_phone: str = ""


@dataclass(frozen=True, slots=True)
class CaixaJudicialDepositPayment:
    """Guia de depósito judicial emitida pela Caixa, identificada no segmento A."""

    beneficiary: IdentifiedParty
    address: PostalAddress
    payment_date: date
    amount: Decimal
    reference: str
    judicial_identifier: str


@dataclass(frozen=True, slots=True)
class BanrisulPayrollPayment:
    """Pagamento salarial com finalidade complementar Banrisul opcional."""

    payment: AccountPayment
    purpose: str | None = None
    address: PostalAddress | None = None


@dataclass(frozen=True, slots=True)
class BanrisulOrderPayment:
    """Ordem de Pagamento Banrisul à disposição do favorecido."""

    beneficiary: IdentifiedParty
    withdrawal_branch: str
    address: PostalAddress
    due_date: date
    nominal_amount: Decimal
    payment_date: date
    payment_amount: Decimal
    reference: str


@dataclass(frozen=True, slots=True)
class BanrisulOrderScheduleInstruction:
    """Alteração de data ou exclusão de OP Banrisul originalmente agendada."""

    original_payment: BanrisulOrderPayment
    action: Literal["reschedule", "cancel"]
    new_payment_date: date | None = None


@dataclass(frozen=True, slots=True)
class PixTransferPayment:
    """Transferência Pix por chave ou por dados bancários, conforme o banco.

    Quando um adaptador oferece suporte, `pix_key=None` solicita Pix por dados
    bancários e exige um `Beneficiary` com `BankAccount`. O tipo de conta e o
    uso ou rejeição de `ispb` dependem do banco. No Pix por chave, os dados da
    conta podem ser usados para conferência, conforme o banco.
    """

    beneficiary: IdentifiedParty | Beneficiary
    payment_date: date
    amount: Decimal
    reference: str
    pix_key: str | None
    message: str = ""
    pix_txid: str | None = None
    ispb: str | None = None


@dataclass(frozen=True, slots=True)
class SantanderStaticQrPixPayment:
    """Pix de QR estático Santander, com chave e TXID opcional no segmento B."""

    payment: PixTransferPayment


@dataclass(frozen=True, slots=True)
class BoletoPayment:
    """Pagamento de boleto com identificação das partes e dados PIX opcionais."""

    barcode: str
    beneficiary_name: str
    due_date: date | None
    title_amount: Decimal
    discount: Decimal
    addition: Decimal
    payment_date: date
    payment_amount: Decimal
    payer_reference: str
    our_number: str
    payer: IdentifiedParty
    beneficiary: IdentifiedParty
    pix_key: str | None = None
    pix_txid: str | None = None
    sacador_avalista: IdentifiedParty | None = None
    dda_linked: bool = False


@dataclass(frozen=True, slots=True)
class BradescoTaxSegment5Data:
    """Informações opcionais SEFAZ-SP do segmento 5 Multipag Bradesco."""

    version: str = ""
    effective_time: str = ""
    revenue_code: str = ""
    municipality_code: str = ""
    license_plate: str = ""
    aiim_number: str = ""
    active_debt: str = ""
    exercise: str = ""
    single_installment: str = ""
    serialization: Literal["bank_numeric", "acbr_compatibility"] = "bank_numeric"


@dataclass(frozen=True, slots=True)
class BradescoSegment5:
    """Complemento opcional do pagamento Multipag Bradesco (segmento 5)."""

    debit_list: str = ""
    debit_time: str = ""
    entry_code: int = 0
    statement_second_line: int = 0
    company_usage: str = ""
    document_type: int = 0
    document_number: str = ""
    document_series: str = ""
    document_issue_date: date | None = None
    judicial_claimant_name: str = ""
    judicial_process_number: str = ""
    judicial_pis_pasep: str = ""
    tax_data: BradescoTaxSegment5Data | None = None


@dataclass(frozen=True, slots=True)
class BradescoSegment5Payment:
    """Pagamento Bradesco acompanhado de um segmento 5 opcional."""

    payment: "AccountPayment | AcbrSupplierSegmentBPayment | BradescoOrderPayment | BoletoPayment | BradescoRetentionPayment | ConcessionPayment | FGTSPayment | GpsPayment | DarfPayment | DarfSimplesPayment | DarfContributorPayment | GareSpPayment | IpvaPayment | DpvatPayment | LicensingPayment"
    segment_5: BradescoSegment5


@dataclass(frozen=True, slots=True)
class ConcessionPayment:
    """Conta de concessionária ou tributo com código de barras de arrecadação."""

    barcode: str
    concessionaire_name: str
    due_date: date
    payment_date: date
    payment_amount: Decimal
    payer_reference: str
    our_number: str = ""


@dataclass(frozen=True, slots=True)
class MunicipalTaxPayment:
    """Pagamento de tributo municipal com código de barras de arrecadação."""

    barcode: str
    taxpayer_name: str
    due_date: date
    payment_date: date
    payment_amount: Decimal
    payer_reference: str


@dataclass(frozen=True, slots=True)
class GnrePayment:
    """Pagamento GNRE ou de tributo estadual com código de barras."""

    barcode: str
    taxpayer_name: str
    due_date: date
    payment_date: date
    payment_amount: Decimal
    payer_reference: str
    state: str
    revenue_code: str
    invoice_number: str = ""


@dataclass(frozen=True, slots=True)
class DarfPayment:
    """Pagamento de DARF com os valores informados pelo chamador."""

    revenue_code: str
    taxpayer_tax_id: str
    taxpayer_name: str
    period: date
    reference: str
    principal_amount: Decimal
    penalty_amount: Decimal
    interest_amount: Decimal
    due_date: date
    payment_date: date
    payer_reference: str
    our_number: str


@dataclass(frozen=True, slots=True)
class DarfContributorPayment:
    """DARF com identificação de contribuinte diferente de CPF/CNPJ."""

    payment: "DarfPayment | DarfSimplesPayment"
    contributor_type: str
    contributor_id: str


@dataclass(frozen=True, slots=True)
class CaixaDarfContributorPayment(DarfContributorPayment):
    """Nome compatível para DARF normal Caixa com identificação alternativa."""


@dataclass(frozen=True, slots=True)
class CaixaLinkedFundsPayment:
    """Extensão Caixa para O/N2 de fundos vinculados com CPF/CNPJ do favorecido."""

    payment: ConcessionPayment | DarfPayment | DarfContributorPayment
    beneficiary_tax_id: str


@dataclass(frozen=True, slots=True)
class CaixaOrderPayment:
    """OP Caixa com o código B.23 e o tipo A.18 declarados pelo convênio."""

    payment: AccountPayment
    beneficiary_document: str
    destination_account_type: str


@dataclass(frozen=True, slots=True)
class DarfSimplesPayment:
    """Pagamento de DARF Simples com os valores informados pelo chamador."""

    taxpayer_tax_id: str
    taxpayer_name: str
    period: date
    gross_revenue: Decimal
    percentage: Decimal
    principal_amount: Decimal
    penalty_amount: Decimal
    interest_amount: Decimal
    payment_date: date
    payer_reference: str
    our_number: str
    due_date: date | None = None


@dataclass(frozen=True, slots=True)
class GpsPayment:
    """Pagamento de GPS com os dados informados pelo chamador."""

    revenue_code: str
    contributor_type: str
    contributor_id: str
    contributor_name: str
    competence: str
    tax_amount: Decimal
    other_entities_amount: Decimal
    monetary_update_amount: Decimal
    payment_date: date
    payer_reference: str
    our_number: str


@dataclass(frozen=True, slots=True)
class CaixaTaxPrintPayment:
    """GPS ou DARF Caixa com dados opcionais de impressão no segmento B."""

    payment: GpsPayment | DarfPayment | DarfContributorPayment | CaixaLinkedFundsPayment
    address: PostalAddress
    phone: str = ""


@dataclass(frozen=True, slots=True)
class FGTSPayment:
    """Guia de FGTS GRF, GRRF ou GRDE com código de barras de arrecadação."""

    revenue_code: str
    contributor_type: str
    contributor_id: str
    contributor_name: str
    barcode: str
    fgts_identifier: str
    seal_number: str
    seal_digit: str
    payment_date: date
    payment_amount: Decimal
    payer_reference: str = ""
    our_number: str = ""
    due_date: date | None = None
    concessionaire_name: str = "CAIXA ECONOMICA FEDERAL"


@dataclass(frozen=True, slots=True)
class GareSpPayment:
    """Pagamento de GARE-SP com os dados informados pelo chamador."""

    tax_type: str
    revenue_code: str
    taxpayer_tax_id: str
    taxpayer_name: str
    due_date: date
    state_registration: str
    label_number: str
    reference: str
    installment_number: str
    revenue_amount: Decimal
    penalty_amount: Decimal
    interest_amount: Decimal
    payment_date: date
    payer_reference: str
    our_number: str
    receipt_messages: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BradescoTaxSegmentB:
    """Complemento B convencional de uma guia tributária Multipag."""

    tax_id: str
    address: PostalAddress
    due_date: date | None = None
    amount: Decimal = Decimal("0")
    abatement: Decimal = Decimal("0")
    discount: Decimal = Decimal("0")
    interest: Decimal = Decimal("0")
    penalty: Decimal = Decimal("0")
    document_code: str = ""
    notice: int = 0
    government_unit_code: int = 0


@dataclass(frozen=True, slots=True)
class BradescoTaxSegmentBPayment:
    """Guia tributária Bradesco acompanhada de um ou mais segmentos B."""

    payment: "GpsPayment | DarfPayment | DarfSimplesPayment | DarfContributorPayment | GareSpPayment | IpvaPayment | DpvatPayment | LicensingPayment | DarjPayment"
    segments_b: tuple[BradescoTaxSegmentB, ...]


@dataclass(frozen=True, slots=True)
class DarjPayment:
    """Pagamento de DARJ com os dados informados pelo chamador."""

    revenue_code: str
    taxpayer_tax_id: str
    taxpayer_name: str
    state_registration: str
    origin_document: str
    principal_amount: Decimal
    monetary_update_amount: Decimal
    mora_amount: Decimal
    penalty_amount: Decimal
    due_date: date
    period_or_installment: str
    payment_date: date
    payer_reference: str
    our_number: str


@dataclass(frozen=True, slots=True)
class IpvaPayment:
    """Pagamento de IPVA com os dados informados pelo chamador."""

    revenue_code: str
    taxpayer_tax_id: str
    taxpayer_name: str
    exercise: str
    renavam: str
    state: str
    municipality: str
    plate: str
    payment_option: str
    new_renavam: str
    amount: Decimal
    payment_date: date
    payer_reference: str
    our_number: str
    due_date: date | None = None
    discount: Decimal = Decimal("0")


@dataclass(frozen=True, slots=True)
class DpvatPayment:
    """Pagamento de DPVAT com os dados informados pelo chamador."""

    revenue_code: str
    taxpayer_tax_id: str
    taxpayer_name: str
    exercise: str
    renavam: str
    state: str
    municipality: str
    plate: str
    new_renavam: str
    amount: Decimal
    payment_date: date
    payer_reference: str
    our_number: str


@dataclass(frozen=True, slots=True)
class SantanderDpvatPayment:
    """DPVAT Santander no Paraná com opção de exercício informada pelo chamador."""

    payment: DpvatPayment
    payment_option: str


@dataclass(frozen=True, slots=True)
class LicensingPayment:
    """Pagamento de licenciamento com os dados informados pelo chamador."""

    revenue_code: str
    taxpayer_tax_id: str
    taxpayer_name: str
    exercise: str
    renavam: str
    state: str
    municipality: str
    plate: str
    withdrawal_option: str
    new_renavam: str
    amount: Decimal
    payment_date: date
    payer_reference: str
    our_number: str
    due_date: date | None = None
    payment_option: str = ""


@dataclass(frozen=True, slots=True)
class SantanderLicensingPayment:
    """Licenciamento SP com valor de expedição do CRLV pelos Correios."""

    payment: LicensingPayment
    shipping_fee: Decimal


@dataclass(frozen=True, slots=True)
class BradescoScheduleInstruction:
    """Manutenção Multipag identificada pelo Nosso Número retornado pelo banco.

    Para tributos N, o reagendamento e a manutenção das guias veiculares
    exigem perfis explícitos. Arrecadação O aceita somente cancelamento.
    ``block`` e ``unblock`` são exclusivos de pagamentos A/J convencionais.
    """

    original_payment: (
        AccountPayment | BradescoOrderPayment | BoletoPayment | ConcessionPayment | DarfPayment | DarfSimplesPayment | DarfContributorPayment | GareSpPayment
        | GpsPayment | IpvaPayment | DpvatPayment | LicensingPayment
    )
    our_number: str
    action: Literal["cancel", "reschedule", "block", "unblock"]
    new_payment_date: date | None = None


@dataclass(frozen=True, slots=True)
class SantanderConventionalSegmentB:
    """Dados convencionais do segmento B Santander para um pagamento em conta."""

    tax_id: str
    address: PostalAddress
    due_date: date | None = None
    amount: Decimal = Decimal("0")
    abatement: Decimal = Decimal("0")
    discount: Decimal = Decimal("0")
    interest: Decimal = Decimal("0")
    penalty: Decimal = Decimal("0")
    government_unit_code: int = 0
    credit_history_code: int | None = field(default=None, kw_only=True)


@dataclass(frozen=True, slots=True)
class SantanderConventionalSegmentBPayment:
    """Pagamento Santander em conta, boleto ou guia federal com segmentos B explícitos."""

    payment: AccountPayment | BoletoPayment | GpsPayment | DarfPayment | DarfContributorPayment
    segments_b: tuple[SantanderConventionalSegmentB, ...]


@dataclass(frozen=True, slots=True)
class SantanderRetentionPayment:
    """Pagamento Santander em conta acompanhado de um ou mais segmentos C de retenção."""

    payment: AccountPayment | SantanderConventionalSegmentBPayment
    retentions: tuple[Cnab240Retention, ...]


@dataclass(frozen=True, slots=True)
class SantanderOctPayment:
    """Ordem de crédito Santander por teleprocessamento (OCT padrão)."""

    oct_code: str
    sender_description: str
    purpose_description: str
    amount: Decimal
    payment_date: date
    reference: str
    collection_agreement: str
    service: str = "20"


@dataclass(frozen=True, slots=True)
class SantanderOrderPayment:
    """Ordem de Pagamento/Recibo Santander à disposição do favorecido."""

    beneficiary: IdentifiedParty
    withdrawal_branch: str
    payment_date: date
    amount: Decimal
    reference: str
    receipt_message: str = ""
    address: PostalAddress | None = None
    due_date: date | None = None
    document_amount: Decimal = Decimal("0")
    abatement: Decimal = Decimal("0")
    discount: Decimal = Decimal("0")
    interest: Decimal = Decimal("0")
    penalty: Decimal = Decimal("0")


@dataclass(frozen=True, slots=True)
class SantanderCashPayment:
    """Pagamento Santander da forma 20 com dados de destino explícitos."""

    payment: SantanderOrderPayment
    destination_account: BankAccount
    clearing_house_code: str


@dataclass(frozen=True, slots=True)
class SantanderScheduleInstruction:
    """Manutenção Santander identificada pelo Nosso Número retornado pelo banco."""

    original_payment: AccountPayment | BoletoPayment | ConcessionPayment | FGTSPayment | PixTransferPayment | SantanderStaticQrPixPayment | SantanderOctPayment | SantanderConventionalSegmentBPayment | SantanderOrderPayment | SantanderCashPayment
    our_number: str
    action: Literal["block", "unblock", "cancel"]
    pix_maintenance_profile: str | None = field(default=None, kw_only=True)
    oct_maintenance_profile: str | None = field(default=None, kw_only=True)
    fgts_maintenance_profile: str | None = field(default=None, kw_only=True)


@dataclass(frozen=True, slots=True)
class SantanderTaxScheduleInstruction:
    """Manutenção de guia tributária identificada pelo Nosso Número Santander."""

    original_payment: GpsPayment | DarfPayment | DarfSimplesPayment | DarfContributorPayment | GareSpPayment | IpvaPayment | DpvatPayment | SantanderDpvatPayment | LicensingPayment | SantanderLicensingPayment
    our_number: str
    action: Literal["block", "unblock", "cancel"]
    acbr_compatibility: bool = False


@dataclass(frozen=True, slots=True)
class SantanderVehicleTaxQuery:
    """Consulta de tributo veicular, sem autorização ou valor de pagamento."""

    tax_kind: Literal["IPVA", "DPVAT", "LICENSING"]
    taxpayer_tax_id: str
    taxpayer_name: str
    exercise: str
    renavam: str
    new_renavam: str
    state: str
    municipality: str
    plate: str
    payment_option: str
    withdrawal_option: str
    query_date: date
    payer_reference: str = ""


@dataclass(frozen=True, slots=True)
class AcbrSupplierSegmentB:
    """Segmento B rico de compatibilidade ACBr para fornecedores."""

    tax_id: str
    address: PostalAddress
    due_date: date | None = None
    amount: Decimal = Decimal("0")
    abatement: Decimal = Decimal("0")
    discount: Decimal = Decimal("0")
    interest: Decimal = Decimal("0")
    penalty: Decimal = Decimal("0")
    document_code: str = ""
    government_unit_code: int = 0
    beneficiary_notice: str = "0"
    ispb: str | None = None


@dataclass(frozen=True, slots=True)
class AcbrSupplierSegmentBPayment:
    """Pagamento em conta com zero ou mais segmentos B ricos de compatibilidade ACBr."""

    payment: AccountPayment | BBTedPayment
    segments_b: tuple[AcbrSupplierSegmentB, ...]


@dataclass(frozen=True, slots=True)
class CecredSupplierSegmentB:
    """Informações do B CECRED nas formas de crédito interno, DOC e TED."""

    tax_id: str
    information_10: str = ""
    information_11: str = ""
    information_12: str = ""
    government_unit_code: int = 0
    ispb: str | None = None


@dataclass(frozen=True, slots=True)
class CecredSupplierSegmentBPayment:
    payment: AccountPayment
    segments_b: tuple[CecredSupplierSegmentB, ...]


@dataclass(frozen=True, slots=True)
class BBTaxSegmentBPayment:
    """Guia tributária BB acompanhada de segmentos B do escritor ACBr."""

    payment: GpsPayment | DarfPayment | DarfSimplesPayment | DarfContributorPayment | GareSpPayment | DarjPayment | IpvaPayment | DpvatPayment | LicensingPayment
    segments_b: tuple[AcbrSupplierSegmentB, ...]


@dataclass(frozen=True, slots=True)
class AcbrSupplierSegmentCPayment:
    """Pagamento em conta com segmentos C de retenção da compatibilidade ACBr."""

    payment: AccountPayment | AcbrSupplierSegmentBPayment | CecredSupplierSegmentBPayment
    retentions: tuple[Cnab240Retention, ...]


@dataclass(frozen=True, slots=True)
class BanrisulTedCitPayment:
    """TED Banrisul com identificação da transação informada pelo chamador."""

    payment: AccountPayment | AcbrSupplierSegmentBPayment | AcbrSupplierSegmentCPayment
    transaction_identifier: str


@dataclass(frozen=True, slots=True)
class ItauSalaryCardPayment:
    """Folha Itaú tipo 30/forma 60, baseada na conta estruturada do favorecido."""

    payment: AccountPayment
    history_code: str | None = None


@dataclass(frozen=True, slots=True)
class ItauPayrollStatementItem:
    """Rubrica de crédito, débito ou acumulado do holerite SISPAG."""

    description: str
    amount: Decimal
    kind: Literal["credit", "debit", "accumulated"]


@dataclass(frozen=True, slots=True)
class ItauPayrollStatement:
    """Dados do holerite Itaú, com finalidade do lote informada pelo integrador."""

    purpose: str
    competence: str
    items: tuple[ItauPayrollStatementItem, ...]
    total_credits: Decimal
    total_debits: Decimal
    net_amount: Decimal
    cost_center: str = ""
    employee_code: str = ""
    job_title: str = ""
    vacation_start: date | None = None
    vacation_end: date | None = None
    income_tax_dependents: int = 0
    family_allowance_dependents: int = 0
    weekly_hours: int = 0
    contribution_salary: Decimal = Decimal("0")
    fgts: Decimal = Decimal("0")
    base_salary: Decimal = Decimal("0")
    income_tax_base: Decimal = Decimal("0")
    fgts_base: Decimal = Decimal("0")
    availability_days: int = 0
    messages: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ItauPayrollPayment:
    """Folha convencional Itaú tipo 30/forma 01, no perfil de remessa ACBr."""

    payment: AccountPayment
    history_code: str | None = None
    address: PostalAddress | None = None
    email: str = ""
    statement: ItauPayrollStatement | None = None


@dataclass(frozen=True, slots=True)
class ItauPayrollStatementInstruction:
    """Comando para demonstrativo de pagamento Itaú já agendado ou efetuado."""

    payment: ItauPayrollPayment
    our_number: str
    action: Literal["include", "change", "delete"]


@dataclass(frozen=True, slots=True)
class ItauOrderPayment:
    """Ordem de Pagamento Itaú à disposição do favorecido em agência de saque."""

    beneficiary: IdentifiedParty
    withdrawal_branch: str
    payment_date: date
    amount: Decimal
    reference: str


@dataclass(frozen=True, slots=True)
class ItauCheckPayment:
    """Cheque Itaú retirado pelo representante do pagador na agência indicada."""

    beneficiary: IdentifiedParty
    pickup_branch: str
    payment_date: date
    amount: Decimal
    reference: str


@dataclass(frozen=True, slots=True)
class ItauElectronicInvoicePayment:
    """Pagamento SISPAG forma 32 por identificação da liquidação de nota fiscal."""

    beneficiary: Beneficiary | IdentifiedParty
    payment_date: date
    amount: Decimal
    reference: str
    identification_type: Literal["1", "2", "3"]
    identification: str = ""


@dataclass(frozen=True, slots=True)
class ItauInvoice:
    """Fatura e retenções complementares do segmento C SISPAG."""

    reference: str
    due_date: date
    nominal_amount: Decimal
    csll: Decimal = Decimal("0")
    pis: Decimal = Decimal("0")
    income_tax: Decimal = Decimal("0")
    iss: Decimal = Decimal("0")
    cofins: Decimal = Decimal("0")
    discount: Decimal = Decimal("0")
    abatement: Decimal = Decimal("0")
    other_deductions: Decimal = Decimal("0")
    interest: Decimal = Decimal("0")
    fine: Decimal = Decimal("0")
    other_additions: Decimal = Decimal("0")


@dataclass(frozen=True, slots=True)
class ItauInvoicePayment:
    """Pagamento Itaú acompanhado por uma ou mais faturas C."""

    payment: AccountPayment | ItauOrderPayment | ItauCheckPayment
    invoices: tuple[ItauInvoice, ...]


@dataclass(frozen=True, slots=True)
class ItauAccountSegmentBPayment:
    """Pagamento Itaú com endereço e e-mail no segmento B."""

    payment: AccountPayment | ItauOrderPayment | ItauCheckPayment | ItauElectronicInvoicePayment | ItauInvoicePayment
    address: PostalAddress
    email: str = ""
    notice: str = "0"


@dataclass(frozen=True, slots=True)
class ItauBoletoSegmentBPayment:
    """Boleto Itaú com endereço, e-mail e faturas opcionais do demonstrativo."""

    payment: BoletoPayment
    address: PostalAddress
    email: str = ""
    invoices: tuple[ItauInvoice, ...] = ()


@dataclass(frozen=True, slots=True)
class ItauTaxSegmentB:
    """Identificação e endereço adicionais do segmento B de guia SISPAG."""

    tax_id: str
    address: PostalAddress
    email: str = ""


@dataclass(frozen=True, slots=True)
class ItauTaxSegmentBPayment:
    """Guia tributária Itaú acompanhada de um ou mais segmentos B."""

    payment: GpsPayment | DarfPayment | DarfSimplesPayment | GareSpPayment | DarjPayment | IpvaPayment | DpvatPayment | LicensingPayment | FGTSPayment
    segments_b: tuple[ItauTaxSegmentB, ...]


@dataclass(frozen=True, slots=True)
class ItauInformativeWPayment:
    """Guia ou arrecadação Itaú com registros W informativos do ACBr."""

    payment: ItauTaxSegmentBPayment | GpsPayment | DarfPayment | DarfSimplesPayment | GareSpPayment | DarjPayment | IpvaPayment | DpvatPayment | LicensingPayment | FGTSPayment | ConcessionPayment | MunicipalTaxPayment | GnrePayment
    information: tuple[tuple[str, ...], ...]


@dataclass(frozen=True, slots=True)
class ItauScheduleInstruction:
    """Comando SISPAG para um pagamento já identificado pelo banco no retorno."""

    payment_form: str
    our_number: str
    action: Literal["cancel", "reschedule", "change_amount"]
    new_payment_date: date | None = None
    new_payment_amount: Decimal | None = None
    payroll: bool = False


@dataclass(frozen=True, slots=True)
class PaymentRemittance:
    """Remessa com um lote de pagamentos em ordem de geração."""

    company: Company
    sequence: int
    generated_at: datetime
    payments: tuple[
        AccountPayment
        | BBTedPayment
        | BBAccountMessagePayment
        | SicoobAccountMessagePayment
        | SicoobSiapePayrollPayment
        | BanrisulPayrollPayment
        | BanrisulOrderPayment
        | BanrisulOrderScheduleInstruction
        | BanrisulTransferReschedule
        | BanrisulTedCitPayment
        | AcbrSupplierSegmentBPayment
        | CecredSupplierSegmentBPayment
        | AcbrSupplierSegmentCPayment
        | BBAccountScheduleCancellation
        | BBJudicialDepositPayment
        | BBPaymentWithComplementaryInformation
        | BBTaxSegmentBPayment
        | BBRetentionPayment
        | PixTransferPayment
        | SantanderStaticQrPixPayment
        | SafraPayrollPayment
        | BoletoPayment
        | BradescoOrderPayment
        | BradescoScheduleInstruction
        | BradescoRetentionPayment
        | BradescoSegment5Payment
        | BradescoTaxSegmentBPayment
        | CaixaPayrollPayment
        | CaixaInstallmentPayment
        | CaixaJudicialDepositPayment
        | CaixaLinkedFundsPayment
        | DarfContributorPayment
        | CaixaOrderPayment
        | CaixaRetentionPayment
        | CaixaTaxPrintPayment
        | ConcessionPayment
        | DarfPayment
        | DarfSimplesPayment
        | DarjPayment
        | DpvatPayment
        | FGTSPayment
        | GareSpPayment
        | GpsPayment
        | GnrePayment
        | IpvaPayment
        | InterPayrollPayment
        | ItauElectronicInvoicePayment
        | ItauInvoicePayment
        | ItauAccountSegmentBPayment
        | ItauBoletoSegmentBPayment
        | ItauOrderPayment
        | ItauCheckPayment
        | ItauPayrollPayment
        | ItauPayrollStatementInstruction
        | ItauSalaryCardPayment
        | ItauTaxSegmentBPayment
        | ItauInformativeWPayment
        | ItauScheduleInstruction
        | MunicipalTaxPayment
        | SantanderConventionalSegmentBPayment
        | SantanderOctPayment
        | SantanderOrderPayment
        | SantanderCashPayment
        | SantanderJudicialTedPayment
        | SantanderFinancialInstitutionTedPayment
        | SantanderRetentionPayment
        | SantanderScheduleInstruction
        | SantanderTaxScheduleInstruction
        | SantanderDpvatPayment
        | SantanderLicensingPayment
        | SantanderVehicleTaxQuery
        | LicensingPayment,
        ...,
    ]
    test_mode: bool = False
