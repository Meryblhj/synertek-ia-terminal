"""SQLAlchemy ORM models for the Cereal Terminal database.

Declarative models mapping to every table in ``terminal_cerealier.db``.
These models replace all raw-SQL queries and prepare the codebase for a
seamless migration from SQLite to SQL Server (or any other RDBMS).

Tables
------
- ``clients``          → :class:`Client`
- ``navires``          → :class:`Navire`
- ``cellules_stockage``→ :class:`CelluleStockage`
- ``escales``          → :class:`Escale`
- ``camions_wagons``   → :class:`CamionWagon`
"""

from sqlalchemy import Column, Integer, Float, String, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Client(Base):
    """Client / buyer of cereal cargo."""

    __tablename__ = "clients"

    id_client = Column(Integer, primary_key=True, autoincrement=True)
    nom_client = Column(String, nullable=False)
    type_client = Column(String)

    def __repr__(self) -> str:
        return f"<Client(id={self.id_client}, nom={self.nom_client!r})>"


class Navire(Base):
    """Vessel carrying cereal cargo to the terminal."""

    __tablename__ = "navires"

    id_navire = Column(Integer, primary_key=True, autoincrement=True)
    nom_navire = Column(String, nullable=False)
    type_cereale = Column(String)
    port_origine = Column(String)
    tonnage_total = Column(Float)
    date_arrivee_prevue = Column(String)  # ISO-8601 date string

    # Relationships
    escales = relationship("Escale", back_populates="navire", lazy="select")

    def __repr__(self) -> str:
        return f"<Navire(id={self.id_navire}, nom={self.nom_navire!r})>"

    def to_dict(self) -> dict:
        """Serialize to a plain dictionary (for JSON responses)."""
        return {
            "id_navire": self.id_navire,
            "nom_navire": self.nom_navire,
            "type_cereale": self.type_cereale,
            "port_origine": self.port_origine,
            "tonnage_total": self.tonnage_total,
            "date_arrivee_prevue": self.date_arrivee_prevue,
        }


class CelluleStockage(Base):
    """Storage silo / cell for cereal commodities."""

    __tablename__ = "cellules_stockage"

    id_cellule = Column(Integer, primary_key=True, autoincrement=True)
    nom_cellule = Column(String, nullable=False)
    capacite_max_tonnes = Column(Float)
    tonnage_actuel = Column(Float)
    type_cereale_stocke = Column(String)

    def __repr__(self) -> str:
        return f"<CelluleStockage(id={self.id_cellule}, nom={self.nom_cellule!r})>"

    def to_dict(self) -> dict:
        """Serialize to a plain dictionary (for JSON responses)."""
        return {
            "id_cellule": self.id_cellule,
            "nom_cellule": self.nom_cellule,
            "capacite_max_tonnes": self.capacite_max_tonnes,
            "tonnage_actuel": self.tonnage_actuel,
            "type_cereale_stocke": self.type_cereale_stocke,
        }


class Escale(Base):
    """Port call / discharge operation linking a vessel to a storage cell."""

    __tablename__ = "escales"

    id_escale = Column(Integer, primary_key=True, autoincrement=True)
    id_navire = Column(Integer, ForeignKey("navires.id_navire"))
    id_cellule = Column(Integer, ForeignKey("cellules_stockage.id_cellule"))
    id_client = Column(Integer, ForeignKey("clients.id_client"))
    tonnage_decharge = Column(Float)
    date_debut = Column(String)  # ISO-8601 date string
    date_fin = Column(String)    # ISO-8601 date string
    statut = Column(String)

    # Relationships
    navire = relationship("Navire", back_populates="escales", lazy="joined")
    cellule = relationship("CelluleStockage", lazy="joined")
    client = relationship("Client", lazy="joined")

    def __repr__(self) -> str:
        return f"<Escale(id={self.id_escale}, navire_id={self.id_navire}, statut={self.statut!r})>"

    def to_dict(self) -> dict:
        """Serialize to a plain dictionary (for JSON responses)."""
        return {
            "id_escale": self.id_escale,
            "nom_navire": self.navire.nom_navire if self.navire else None,
            "tonnage_decharge": self.tonnage_decharge,
            "date_debut": self.date_debut,
            "date_fin": self.date_fin,
            "statut": self.statut,
        }


class CamionWagon(Base):
    """Truck or rail wagon used for inland evacuation of cargo."""

    __tablename__ = "camions_wagons"

    id_transport = Column(Integer, primary_key=True, autoincrement=True)
    type_transport = Column(String)
    immatriculation = Column(String)
    id_cellule = Column(Integer, ForeignKey("cellules_stockage.id_cellule"))
    id_client = Column(Integer, ForeignKey("clients.id_client"))
    tonnage_charge = Column(Float)
    date_chargement = Column(String)  # ISO-8601 date string

    # Relationships
    cellule = relationship("CelluleStockage", lazy="joined")
    client = relationship("Client", lazy="joined")

    def __repr__(self) -> str:
        return f"<CamionWagon(id={self.id_transport}, type={self.type_transport!r})>"
