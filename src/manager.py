"""Manager class for handling apartment management operations."""

from datetime import datetime

from src.models import (
    Apartment,
    ApartmentEvent,
    ApartmentSettlement,
    Bill,
    Parameters,
    Tenant,
    TenantBlacklistEntry,
    TenantSettlement,
    Transfer,
)


class Manager:
    """Manager class responsible for loading data and providing methods
    to manage apartments, tenants, transfers, bills, and apartment events.

    Attributes:
        parameters (Parameters): Configuration object containing file paths and limits.
        apartments (dict[str, Apartment]): Mapping of apartment keys to Apartment instances.
        tenants (dict[str, Tenant]): Mapping of tenant keys/IDs to Tenant instances.
        transfers (List[Transfer]): List of financial transfer records.
        bills (List[Bill]): List of utility/apartment bill records.
        tenants_blacklist (List[TenantBlacklistEntry]): List of blacklisted tenants.
        apartment_events (List[ApartmentEvent]): List of events/issues related to apartments.

    Example:
    -------
        >>> params = Parameters()
        >>> manager = Manager(params)
        >>> isinstance(manager.apartments, dict)
        True

    """

    def __init__(self, parameters: Parameters):
        """Initialize the Manager instance and load initial data.

        Args:
            parameters (Parameters): Configuration parameters with JSON paths and limits.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.parameters.max_transfer_pln
            4500.0

        """
        self.parameters = parameters

        self.apartments = {}
        self.tenants = {}
        self.transfers = []
        self.bills = []
        self.tenants_blacklist = []
        self.apartment_events = []

        self.load_data()

    def load_data(self):
        """Load data from JSON files specified in the parameters.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.load_data()

        """
        self.apartments = Apartment.from_json_file(self.parameters.apartments_json_path)
        self.tenants = Tenant.from_json_file(self.parameters.tenants_json_path)
        self.transfers = Transfer.from_json_file(self.parameters.transfers_json_path)
        self.bills = Bill.from_json_file(self.parameters.bills_json_path)
        self.tenants_blacklist = TenantBlacklistEntry.from_json_file(
            self.parameters.tenants_blacklist_json_path,
        )

    def load_additional_data(self):
        """Load additional data such as apartment events from JSON files.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.load_additional_data()
            >>> isinstance(manager.apartment_events, list)
            True

        """
        self.apartment_events = ApartmentEvent.from_json_file(
            self.parameters.apartment_events_json_path,
        )

    def generate_apartment_events_report(
        self,
        apartment_key: str,
        only_unsolved: bool = True,
    ) -> list[ApartmentEvent]:
        """Generate a report of apartment events for a given apartment key.

        Args:
            apartment_key (str): Unique key of the apartment.
            only_unsolved (bool): If True, return only unsolved events. Defaults to True.

        Returns:
            List[ApartmentEvent]: Matching events for the apartment.

        Raises:
            ValueError: If `apartment_key` does not exist in `self.apartments`.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.load_additional_data()
            >>> events = manager.generate_apartment_events_report("apt_1", only_unsolved=True)
            >>> isinstance(events, list)
            True

        """
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return [
            event
            for event in self.apartment_events
            if event.apartment == apartment_key
            and (not event.solved or not only_unsolved)
        ]

    def check_tenants_apartment_keys(self) -> bool:
        """Check if all tenants have valid apartment keys that exist in the apartments data.

        Returns:
            bool: True if all tenants reference an existing apartment, False otherwise.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> isinstance(manager.check_tenants_apartment_keys(), bool)
            True

        """
        for tenant in self.tenants.values():
            if tenant.apartment not in self.apartments:
                return False
        return True

    def get_apartment(self, apartment_key: str) -> Apartment | None:
        """Get an apartment by its key.

        Args:
            apartment_key (str): Unique key of the apartment.

        Returns:
            Apartment | None: The Apartment object if found, otherwise None.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> apt = manager.get_apartment("apt_1")
            >>> apt is None or apt.key == "apt_1"
            True

        """
        return self.apartments.get(apartment_key, None)

    def get_apartment_costs(
        self,
        apartment_key: str,
        year: int = None,
        month: int = None,
    ) -> float | None:
        """Calculate the total costs for a given apartment, optionally filtered by year/month.

        Args:
            apartment_key (str): Unique key of the apartment.
            year (int | None): Optional settlement year filter.
            month (int | None): Optional settlement month filter (1-12).

        Returns:
            float | None: Total cost in PLN, or None if the apartment does not exist.

        Raises:
            ValueError: If `month` is provided and is outside the 1-12 range.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> costs = manager.get_apartment_costs("apt_1", year=2024, month=5)
            >>> costs is None or isinstance(costs, float)
            True

        """
        if month is not None and (month < 1 or month > 12):
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = 0.0
        for bill in self.bills:
            if (
                bill.apartment == apartment_key
                and (year is None or bill.settlement_year == year)
                and (month is None or bill.settlement_month == month)
            ):
                total_cost += bill.amount_pln
        return total_cost

    def get_settlement(
        self,
        apartment_key: str,
        year: int,
        month: int,
    ) -> ApartmentSettlement | None:
        """Get the apartment settlement for a given apartment key, year, and month.

        Args:
            apartment_key (str): Unique key of the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1-12).

        Returns:
            ApartmentSettlement | None: Settlement summary for the apartment, or None if not found.

        Raises:
            ValueError: If `month` is outside the 1-12 range.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> settlement = manager.get_settlement("apt_1", 2024, 5)
            >>> settlement is None or settlement.month == 5
            True

        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = self.get_apartment_costs(apartment_key, year, month)
        if total_cost is None:
            return None

        return ApartmentSettlement(
            key=f"{apartment_key}-{year}-{month}",
            apartment=apartment_key,
            year=year,
            month=month,
            total_due_pln=total_cost,
        )

    def create_tenants_settlements(
        self,
        apartment_settlement: ApartmentSettlement,
    ) -> list[TenantSettlement] | None:
        """Create tenant settlements based on the apartment settlement.

        Args:
            apartment_settlement (ApartmentSettlement): Settlement data for the apartment.

        Returns:
            List[TenantSettlement] | None: List of per-tenant settlements, or None if apartment is unknown.

        Raises:
            ValueError: If `apartment_settlement.month` is outside the 1-12 range.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> settlement = ApartmentSettlement(
            ...     key="apt_1-2024-5", apartment="apt_1", year=2024, month=5, total_due_pln=600.0
            ... )
            >>> result = manager.create_tenants_settlements(settlement)
            >>> result is None or isinstance(result, list)
            True

        """
        if apartment_settlement.month < 1 or apartment_settlement.month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_settlement.apartment not in self.apartments:
            return None
        tenants_in_apartment = [
            tenant
            for tenant in self.tenants.values()
            if tenant.apartment == apartment_settlement.apartment
        ]
        if not tenants_in_apartment:
            return []

        return [
            TenantSettlement(
                tenant=tenant.name,
                apartment_settlement=apartment_settlement.key,
                month=apartment_settlement.month,
                year=apartment_settlement.year,
                total_due_pln=apartment_settlement.total_due_pln
                / len(tenants_in_apartment),
            )
            for tenant in tenants_in_apartment
        ]

    def get_debtors(self, apartment_key: str, year: int, month: int) -> list[str]:
        """Get a list of tenant names (debtors) for a given apartment key, year, and month.

        Args:
            apartment_key (str): Unique key of the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1-12).

        Returns:
            List[str]: Names of tenants whose paid amount is less than their due amount.

        Raises:
            ValueError: If `month` is outside the 1-12 range.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> debtors = manager.get_debtors("apt_1", 2024, 5)
            >>> isinstance(debtors, list)
            True

        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        output = []
        settlement = self.get_settlement(apartment_key, year, month)
        tenant_settlements = self.create_tenants_settlements(settlement)

        for tenant_settlement in tenant_settlements:
            tenant_transfers = [
                transfer
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant_settlement.tenant
                and transfer.settlement_year == year
                and transfer.settlement_month == month
            ]
            total_paid = sum(
                transfer.amount_pln
                for transfer in tenant_transfers
                if transfer.settlement_year == year
                and transfer.settlement_month == month
            )
            if total_paid < tenant_settlement.total_due_pln:
                output.append(tenant_settlement.tenant)
        return output

    def calculate_tax(self, year: int, month: int, tax_rate: float) -> float:
        """Calculate the tax amount based on the total income from transfers.

        Args:
            year (int): Settlement year.
            month (int): Settlement month.
            tax_rate (float): Tax rate multiplier (e.g., 0.085 for 8.5%).

        Returns:
            float: Rounded tax amount for the given period.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> tax = manager.calculate_tax(year=2024, month=5, tax_rate=0.085)
            >>> isinstance(tax, float)
            True

        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year and transfer.settlement_month == month
        )
        return round(total_income * tax_rate, 0)

    def check_deposits(self) -> float:
        """Check if the total deposits from tenants cover the total due amounts.

        Returns:
            float: Difference between total received deposit transfers and expected deposits.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> diff = manager.check_deposits()
            >>> isinstance(diff, float)
            True

        """
        total_deposits = 0.0
        total_due = 0.0
        for _, tenant in self.tenants.items():
            total_deposits += sum(
                transfer.amount_pln
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant.name
                and transfer.type == "deposit"
            )
            total_due += tenant.deposit_pln

        return total_deposits - total_due

    def get_annual_balance(self, year: int) -> float:
        """Calculate the annual balance for a given year based on transfers and bills.

        Args:
            year (int): The year for which to calculate the balance.

        Returns:
            float: The annual balance (total transfer income minus total bills).

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> balance = manager.get_annual_balance(year=2023)
            >>> isinstance(balance, (int, float))
            True

        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year
        )
        total_due = sum(
            bill.amount_pln for bill in self.bills if bill.settlement_year == year
        )
        return total_income - total_due

    def has_any_bills(self, apartment_key: str, year: int, month: int) -> bool:
        """Check if there are any bills for a given apartment key, year, and month.

        Args:
            apartment_key (str): Unique key of the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1-12).

        Returns:
            bool: True if at least one matching bill exists, False otherwise.

        Raises:
            ValueError: If `month` is outside the 1-12 range or `apartment_key` does not exist.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> has_bills = manager.has_any_bills("apt_1", 2024, 5)
            >>> isinstance(has_bills, bool)
            True

        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return any(
            bill
            for bill in self.bills
            if bill.apartment == apartment_key
            and bill.settlement_year == year
            and bill.settlement_month == month
        )

    def check_transfers_amount_range(self) -> bool:
        """Check if all transfers have amounts within the specified range in parameters.

        Returns:
            bool: True if all transfers are within allowed min/max bounds, False otherwise.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.check_transfers_amount_range() in (True, False)
            True

        """
        for transfer in self.transfers:
            if (
                transfer.amount_pln > self.parameters.max_transfer_pln
                or transfer.amount_pln < -self.parameters.max_refund_pln
            ):
                return False
        return True

    def check_tenant_blacklist(self, tenant_name: str) -> bool:
        """Check if a tenant is in the blacklist.

        Args:
            tenant_name (str): Name of the tenant to check.

        Returns:
            bool: True if the tenant is present in `self.tenants_blacklist`, False otherwise.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.check_tenant_blacklist("Jan Kowalski") in (True, False)
            True

        """
        return any(
            entry for entry in self.tenants_blacklist if entry.tenant == tenant_name
        )

    def check_transfers_tenant(self) -> bool:
        """Check if all transfers are associated with valid tenants and their agreement dates.

        Returns:
            bool: True if all transfers reference a known tenant within agreement years, False otherwise.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.check_transfers_tenant() in (True, False)
            True

        """
        for transfer in self.transfers:
            if transfer.tenant not in self.tenants:
                return False
            if (
                transfer.settlement_year is not None
                and transfer.settlement_month is not None
            ):
                agreement_from = self.tenants[transfer.tenant].date_agreement_from
                agreement_from = datetime.strptime(agreement_from, "%Y-%m-%d").date()
                agreement_to = self.tenants[transfer.tenant].date_agreement_to
                agreement_to = datetime.strptime(agreement_to, "%Y-%m-%d").date()
                if (transfer.settlement_year < agreement_from.year) or (
                    transfer.settlement_year > agreement_to.year
                ):
                    return False

        return True
